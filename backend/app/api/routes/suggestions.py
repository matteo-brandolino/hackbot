import uuid
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import Session, col, func, select

from app.api.deps import LLMDep, ProjectDep, SessionDep, llm_problem
from app.api.routes.app_map import summaries
from app.app_map import rebuild
from app.labels import INSTRUCTIONS, Unlabelled, label_endpoints
from app.llm import LLMError, with_program_rules
from app.models import (
    Endpoint,
    EndpointScope,
    EndpointSummary,
    Exchange,
    ExchangeContent,
    FunctionalArea,
    Project,
    SuggestedArea,
    SuggestionsPublic,
    SuggestionsReview,
)
from app.paths import STATIC
from app.samples import sample_parameters

# Captures of each endpoint that parameter names are read from, and how much of
# them. Enough for names: values are not sent.
SAMPLED = 3
SAMPLED_BYTES = 65_536

router = APIRouter(prefix="/projects/{project_id}/suggestions", tags=["suggestions"])


def _areas(session: Session, project_id: uuid.UUID) -> list[FunctionalArea]:
    statement = (
        select(FunctionalArea)
        .where(FunctionalArea.project_id == project_id)
        .where(~col(FunctionalArea.removed))
        .order_by(col(FunctionalArea.position))
    )
    return list(session.exec(statement))


def _endpoints(session: Session, project_id: uuid.UUID) -> list[Endpoint]:
    statement = (
        select(Endpoint)
        .where(Endpoint.project_id == project_id)
        .where(~col(Endpoint.removed))
    )
    return list(session.exec(statement))


def _to_public(session: Session, project: Project) -> SuggestionsPublic:
    suggested = [e for e in _endpoints(session, project.id) if e.suggested_area]
    names = {e.id: e.suggested_area or "" for e in suggested}
    grouped: dict[str, list[EndpointSummary]] = defaultdict(list)
    for summary in summaries(session, project, suggested):
        grouped[names[summary.id]].append(summary)
    existing = {a.name.casefold() for a in _areas(session, project.id)}
    return SuggestionsPublic(
        areas=[
            SuggestedArea(
                name=name, existing=name.casefold() in existing, endpoints=endpoints
            )
            for name, endpoints in sorted(grouped.items())
        ]
    )


def _parameter_names(session: Session, summary: EndpointSummary) -> list[str]:
    requests = session.exec(
        select(Exchange.path, func.substring(ExchangeContent.request, 1, SAMPLED_BYTES))
        .join(ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id)
        .where(Exchange.endpoint_id == summary.id)
        .order_by(col(Exchange.position).desc())
        .limit(SAMPLED)
    )
    parameters = sample_parameters(summary.path, requests)
    # Those of the path are already in it.
    return list(dict.fromkeys(p.name for p in parameters if p.place != "path"))


def _to_label(session: Session, project: Project) -> tuple[list[str], list[Unlabelled]]:
    """The areas made by hand, and the endpoints nobody has placed yet."""
    areas = _areas(session, project.id)
    by_hand = {a.id: a.name for a in areas if a.edited or a.host is None}
    skipped = {*by_hand, *(a.id for a in areas if a.prefix == STATIC)}
    candidates = [
        e
        for e in _endpoints(session, project.id)
        if not e.placed and e.area_id not in skipped
    ]
    return list(by_hand.values()), [
        Unlabelled(s.id, s.methods, s.host, s.path, _parameter_names(session, s))
        for s in summaries(session, project, candidates)
        if s.scope != EndpointScope.out_of_scope
    ]


@router.get("/", response_model=SuggestionsPublic)
def read_suggestions(session: SessionDep, project: ProjectDep) -> Any:
    """
    The areas the AI proposed, still to be decided on.
    """
    return _to_public(session, project)


@router.post("/", response_model=SuggestionsPublic)
def suggest(session: SessionDep, project: ProjectDep, llm: LLMDep) -> Any:
    """
    Ask the AI for functional areas. The map does not change.

    What was placed or named by hand is left alone, and so are static files and
    what is out of scope.
    """
    names, endpoints = _to_label(session, project)
    if not endpoints:
        raise HTTPException(
            status_code=409,
            detail="There is nothing to sort: every endpoint is static, out of "
            "scope, or already in an area you chose",
        )
    system = with_program_rules(INSTRUCTIONS, project.program_rules)
    session.commit()  # frees the connection during the slow calls
    try:
        for labels in label_endpoints(llm, system, names, endpoints):
            # Saved call by call: what arrived survives if the next one fails.
            for endpoint in session.exec(
                select(Endpoint)
                .where(col(Endpoint.id).in_(labels))
                .where(~col(Endpoint.placed))
            ):
                endpoint.suggested_area = labels[endpoint.id]
                session.add(endpoint)
            session.commit()
    except LLMError as error:
        raise llm_problem(error) from error
    return _to_public(session, project)


@router.post("/review", response_model=SuggestionsPublic)
def review(session: SessionDep, project: ProjectDep, body: SuggestionsReview) -> Any:
    """
    Accept areas, with the name and endpoints the hunter settled on, or dismiss
    suggestions. What is accepted counts as placed by hand.
    """
    endpoints = {e.id: e for e in _endpoints(session, project.id)}
    for accepted in body.accept:
        chosen = [endpoints[i] for i in accepted.endpoint_ids if i in endpoints]
        if not chosen:
            continue
        area = _area_for(session, project, accepted.name, chosen)
        for endpoint in chosen:
            endpoint.area_id = area.id
            endpoint.placed = True
            endpoint.suggested_area = None
            session.add(endpoint)
        session.flush()
    for endpoint_id in body.dismiss:
        if dismissed := endpoints.get(endpoint_id):
            dismissed.suggested_area = None
            session.add(dismissed)
    rebuild(session, project.id)
    session.commit()
    return _to_public(session, project)


def _area_for(
    session: Session, project: Project, name: str, chosen: list[Endpoint]
) -> FunctionalArea:
    """The area with that name: existing, renamed or new."""
    areas = _areas(session, project.id)
    for area in areas:
        if area.name.casefold() == name.casefold():
            # It must outlive the automatic ones, now that it was chosen.
            area.edited = True
            session.add(area)
            return area

    # An automatic area, such as /users, that goes in whole takes the new name:
    # the traffic that will land in it belongs there too.
    ids = {e.id for e in chosen}
    content: dict[uuid.UUID | None, set[uuid.UUID]] = defaultdict(set)
    for endpoint in _endpoints(session, project.id):
        content[endpoint.area_id].add(endpoint.id)
    whole = [
        a
        for a in areas
        if a.prefix and a.prefix != STATIC and not a.edited and content[a.id]
        if content[a.id] <= ids
    ]
    if whole:
        area = max(whole, key=lambda a: len(content[a.id]))
        area.name = name
        area.edited = True
    else:
        position = max((a.position for a in areas), default=-1) + 1
        area = FunctionalArea(project_id=project.id, name=name, position=position)
    session.add(area)
    session.flush()
    return area
