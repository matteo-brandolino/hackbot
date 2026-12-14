import uuid
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import Session, col, func, select

from app.api.deps import ProjectDep, SessionDep
from app.models import (
    Message,
    Project,
    ProjectCreate,
    ProjectPublic,
    ProjectsPublic,
    ScopeCounts,
    ScopeRule,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _to_public(session: Session, projects: list[Project]) -> list[ProjectPublic]:
    counts: dict[uuid.UUID, dict[str, int]] = defaultdict(dict)
    statement = (
        select(ScopeRule.project_id, ScopeRule.classification, func.count())
        .where(col(ScopeRule.project_id).in_([project.id for project in projects]))
        .group_by(col(ScopeRule.project_id), col(ScopeRule.classification))
    )
    for project_id, classification, count in session.exec(statement):
        counts[project_id][classification] = count
    return [
        ProjectPublic.model_validate(
            project, update={"scope_counts": ScopeCounts(**counts[project.id])}
        )
        for project in projects
    ]


@router.get("/", response_model=ProjectsPublic)
def read_projects(session: SessionDep) -> Any:
    """
    List projects, newest first.
    """
    statement = select(Project).order_by(col(Project.created_at).desc())
    projects = _to_public(session, list(session.exec(statement).all()))
    return ProjectsPublic(data=projects, count=len(projects))


@router.post("/", response_model=ProjectPublic, status_code=201)
def create_project(session: SessionDep, project_in: ProjectCreate) -> Any:
    """
    Create a project. Scope is optional and is added separately.
    """
    name = project_in.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Give the project a name")
    project = Project(name=name)
    session.add(project)
    session.commit()
    session.refresh(project)
    return _to_public(session, [project])[0]


@router.get("/{project_id}", response_model=ProjectPublic)
def read_project(session: SessionDep, project: ProjectDep) -> Any:
    """
    Get a project.
    """
    return _to_public(session, [project])[0]


@router.delete("/{project_id}")
def delete_project(session: SessionDep, project: ProjectDep) -> Message:
    """
    Delete a project and everything in it.
    """
    session.delete(project)
    session.commit()
    return Message(message="Project deleted")
