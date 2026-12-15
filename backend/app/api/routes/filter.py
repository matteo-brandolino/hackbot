from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import Session, col, func, select

from app import noise
from app.api.deps import ProjectDep, SessionDep
from app.app_map import rebuild
from app.exclusion import refresh
from app.models import Exchange, FilterInput, FilterPublic, Project

router = APIRouter(prefix="/projects/{project_id}/filter", tags=["filter"])


def _to_public(session: Session, project: Project) -> FilterPublic:
    hidden = session.exec(
        select(func.count())
        .select_from(Exchange)
        .where(Exchange.project_id == project.id)
        .where(col(Exchange.excluded_by).is_not(None))
    ).one()
    return FilterPublic(
        extensions=project.excluded_extensions,
        hosts=project.excluded_hosts,
        default_extensions=list(noise.EXTENSIONS),
        default_hosts=list(noise.HOSTS),
        hidden=hidden,
    )


def _parse(entries: list[str], parse: Callable[[str], str]) -> list[str]:
    try:
        return list(dict.fromkeys(parse(entry) for entry in entries))
    except noise.InvalidEntry as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/", response_model=FilterPublic)
def read_filter(session: SessionDep, project: ProjectDep) -> Any:
    """
    The extensions and hosts a sync leaves out as noise.
    """
    return _to_public(session, project)


@router.put("/", response_model=FilterPublic)
def save_filter(session: SessionDep, project: ProjectDep, body: FilterInput) -> Any:
    """
    Replace the noise filter. What is already stored is hidden or shown again.
    """
    project.excluded_extensions = _parse(body.extensions, noise.parse_extension)
    project.excluded_hosts = _parse(body.hosts, noise.parse_host)
    session.add(project)
    refresh(session, project)
    rebuild(session, project.id)
    session.commit()
    return _to_public(session, project)
