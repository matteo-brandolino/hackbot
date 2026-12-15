import re
import uuid
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import Session, col, func, select

from app.api.deps import ProjectDep, SessionDep
from app.app_map import endpoint_key, rebuild
from app.exclusion import confirmed_rules
from app.models import (
    AreaInput,
    AreaPublic,
    Endpoint,
    EndpointCreate,
    EndpointDetail,
    EndpointScope,
    EndpointSummary,
    EndpointUpdate,
    Exchange,
    ExchangeContent,
    Exclusion,
    FunctionalArea,
    MapPublic,
    Note,
    NoteLevel,
    NoteStatus,
    Project,
    ScopeRuleInput,
    Verdict,
)
from app.notes import count_endpoint_notes, count_notes, move_notes
from app.paths import STATIC, InvalidTemplate, matches, parse_template
from app.samples import sample_parameters
from app.scope import evaluate

# The latest captures of an endpoint that its parameters are read from.
SAMPLED = 50

router = APIRouter(prefix="/projects/{project_id}/map", tags=["map"])


def _get_endpoint(
    session: Session, project: Project, endpoint_id: uuid.UUID
) -> Endpoint:
    endpoint = session.get(Endpoint, endpoint_id)
    if not endpoint or endpoint.project_id != project.id:
        raise HTTPException(status_code=404, detail="Endpoint not found")
    return endpoint


def _get_area(session: Session, project: Project, area_id: uuid.UUID) -> FunctionalArea:
    area = session.get(FunctionalArea, area_id)
    if not area or area.project_id != project.id or area.removed:
        raise HTTPException(status_code=404, detail="Area not found")
    return area


def _scope_of(
    endpoint: Endpoint, hits: int, outside: int, rules: list[ScopeRuleInput] | None
) -> EndpointScope:
    """Judged on the real requests; on the path itself if there are none."""
    if rules is None:
        return EndpointScope.no_scope
    if hits:
        if not outside:
            return EndpointScope.in_scope
        return EndpointScope.out_of_scope if outside == hits else EndpointScope.mixed
    try:
        verdict, _ = evaluate(rules, f"https://{endpoint.host}{endpoint.path}")
    except ValueError:
        return EndpointScope.no_scope
    inside = verdict == Verdict.in_scope
    return EndpointScope.in_scope if inside else EndpointScope.out_of_scope


def summaries(
    session: Session, project: Project, endpoints: list[Endpoint]
) -> list[EndpointSummary]:
    """Those with traffic or written by hand, sorted by host and path."""
    scoped = project.scope_confirmed_at is not None
    rules = confirmed_rules(session, project.id) if scoped else None
    traffic = {
        endpoint_id: (methods, hits, outside)
        for endpoint_id, methods, hits, outside in session.exec(
            select(
                Exchange.endpoint_id,
                func.array_agg(func.distinct(Exchange.method)),
                func.count(),
                func.count().filter(col(Exchange.excluded_by) == Exclusion.scope),
            )
            .where(Exchange.project_id == project.id)
            .where(col(Exchange.endpoint_id).in_([e.id for e in endpoints]))
            .group_by(col(Exchange.endpoint_id))
        )
    }
    notes = count_endpoint_notes(session, project.id)
    suggested = count_endpoint_notes(session, project.id, NoteStatus.suggestion)
    found = []
    for endpoint in endpoints:
        methods, hits, outside = traffic.get(endpoint.id, ([], 0, 0))
        if hits or endpoint.pinned:
            scope = _scope_of(endpoint, hits, outside, rules)
            update = {
                "methods": sorted(methods),
                "hits": hits,
                "scope": scope,
                "notes": notes[endpoint.id],
                "suggested_notes": suggested[endpoint.id],
            }
            found.append(EndpointSummary.model_validate(endpoint, update=update))
    return sorted(found, key=lambda e: (e.host, e.path))


def _to_map(session: Session, project: Project) -> MapPublic:
    endpoints = list(
        session.exec(select(Endpoint).where(Endpoint.project_id == project.id))
    )
    removed = {e.id for e in endpoints if e.removed}
    visible = summaries(session, project, endpoints)
    grouped: dict[uuid.UUID | None, list[EndpointSummary]] = defaultdict(list)
    for summary in visible:
        if summary.id not in removed:
            grouped[summary.area_id].append(summary)
    areas = session.exec(
        select(FunctionalArea)
        .where(FunctionalArea.project_id == project.id)
        .where(~col(FunctionalArea.removed))
        .order_by(col(FunctionalArea.position))
    )
    notes = count_notes(session, project.id, NoteLevel.area)
    return MapPublic(
        areas=[
            AreaPublic(
                id=a.id,
                name=a.name,
                host=a.host,
                static=a.prefix == STATIC,
                notes=notes[a.id],
                endpoints=grouped[a.id],
            )
            for a in sorted(areas, key=lambda a: a.prefix == STATIC)
        ],
        loose=grouped[None],
        removed=[s for s in visible if s.id in removed],
    )


def _to_detail(session: Session, project: Project, endpoint: Endpoint) -> Any:
    summary = next(iter(summaries(session, project, [endpoint])), None)
    if summary is None:
        raise HTTPException(status_code=404, detail="This endpoint has no traffic left")
    requests = session.exec(
        select(Exchange.path, ExchangeContent.request)
        .join(ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id)
        .where(Exchange.endpoint_id == endpoint.id)
        .order_by(col(Exchange.position).desc())
        .limit(SAMPLED)
    )
    return EndpointDetail(
        **summary.model_dump(),
        removed=endpoint.removed,
        parameters=sample_parameters(endpoint.path, requests),
    )


@router.get("/", response_model=MapPublic)
def read_map(session: SessionDep, project: ProjectDep) -> Any:
    """
    The endpoints of the application, grouped in functional areas.
    """
    return _to_map(session, project)


@router.post("/areas", response_model=MapPublic)
def create_area(session: SessionDep, project: ProjectDep, body: AreaInput) -> Any:
    """
    Add an empty area.
    """
    last = session.exec(
        select(func.max(FunctionalArea.position)).where(
            FunctionalArea.project_id == project.id
        )
    ).one()
    position = 0 if last is None else last + 1
    session.add(
        FunctionalArea(project_id=project.id, name=body.name, position=position)
    )
    session.commit()
    return _to_map(session, project)


@router.put("/areas/{area_id}", response_model=MapPublic)
def rename_area(
    session: SessionDep, project: ProjectDep, area_id: uuid.UUID, body: AreaInput
) -> Any:
    """
    Rename an area. New traffic keeps landing in it.
    """
    area = _get_area(session, project, area_id)
    area.name = body.name
    area.edited = True
    session.add(area)
    session.commit()
    return _to_map(session, project)


@router.delete("/areas/{area_id}", response_model=MapPublic)
def delete_area(session: SessionDep, project: ProjectDep, area_id: uuid.UUID) -> Any:
    """
    Delete an area. Its endpoints stay, and its notes move to the project.
    """
    area = _get_area(session, project, area_id)
    for note in session.exec(select(Note).where(Note.target_id == area.id)):
        note.body = f"From the deleted area “{area.name}”:\n\n{note.body}"
        note.level = NoteLevel.project
        note.target_id = project.id
        session.add(note)
    for endpoint in session.exec(select(Endpoint).where(Endpoint.area_id == area.id)):
        endpoint.area_id = None
        endpoint.placed = False
        session.add(endpoint)
    session.flush()
    if area.host is None:
        session.delete(area)
    else:
        area.removed = True
        session.add(area)
    rebuild(session, project.id)
    session.commit()
    return _to_map(session, project)


@router.post("/endpoints", response_model=EndpointDetail)
def create_endpoint(
    session: SessionDep, project: ProjectDep, body: EndpointCreate
) -> Any:
    """
    Add an endpoint by hand. Matching traffic goes to it, past and future.
    """
    host = body.host.strip().lower()
    if not re.fullmatch(r"[^\s/?#@\x00]+", host):
        raise HTTPException(status_code=422, detail="Write a host: shop.example.com")
    path = _parse(body.path)
    if body.area_id:
        _get_area(session, project, body.area_id)
    key = endpoint_key(host, path)
    endpoint = session.exec(
        select(Endpoint).where(
            Endpoint.project_id == project.id, col(Endpoint.key) == key
        )
    ).first()
    if endpoint and not endpoint.removed and summaries(session, project, [endpoint]):
        raise HTTPException(status_code=409, detail="That endpoint is already there")
    if not endpoint:
        endpoint = Endpoint(project_id=project.id, host=host, path=path, key=key)
    endpoint.pinned = True
    endpoint.removed = False
    if body.area_id:
        endpoint.area_id = body.area_id
        endpoint.placed = True
    session.add(endpoint)
    rebuild(session, project.id)
    session.commit()
    return _to_detail(session, project, endpoint)


def _parse(path: str) -> str:
    try:
        return parse_template(path)
    except InvalidTemplate as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/endpoints/{endpoint_id}", response_model=EndpointDetail)
def read_endpoint(
    session: SessionDep, project: ProjectDep, endpoint_id: uuid.UUID
) -> Any:
    """
    One endpoint, with the parameters seen in its latest requests.
    """
    endpoint = _get_endpoint(session, project, endpoint_id)
    return _to_detail(session, project, endpoint)


@router.patch("/endpoints/{endpoint_id}", response_model=EndpointDetail)
def update_endpoint(
    session: SessionDep,
    project: ProjectDep,
    endpoint_id: uuid.UUID,
    body: EndpointUpdate,
) -> Any:
    """
    Change the path, move to another area (null: back to the automatic one),
    remove or restore. Syncs respect all of it.
    """
    endpoint = _get_endpoint(session, project, endpoint_id)
    if body.path is not None:
        _change_path(session, endpoint, _parse(body.path))
    if "area_id" in body.model_fields_set:
        if body.area_id:
            _get_area(session, project, body.area_id)
        endpoint.area_id = body.area_id
        endpoint.placed = body.area_id is not None
        endpoint.suggested_area = None
    if body.removed is not None:
        endpoint.removed = body.removed
    session.add(endpoint)
    rebuild(session, project.id)
    session.commit()
    return _to_detail(session, project, endpoint)


def _change_path(session: Session, endpoint: Endpoint, path: str) -> None:
    """`/user/alice` becomes `/user/{name}`, and takes in what matches."""
    if path == endpoint.path:
        return
    own = session.exec(
        select(Exchange.path).where(Exchange.endpoint_id == endpoint.id).distinct()
    ).all()
    if own and not any(matches(path, p) for p in own):
        raise HTTPException(
            status_code=422,
            detail="None of this endpoint's requests match that path",
        )
    key = endpoint_key(endpoint.host, path)
    same = session.exec(
        select(Endpoint).where(
            Endpoint.project_id == endpoint.project_id, col(Endpoint.key) == key
        )
    ).first()
    if same:
        move_notes(session, same.id, endpoint.id)
        session.delete(same)
        session.flush()
    endpoint.path = path
    endpoint.key = key
    endpoint.pinned = True
