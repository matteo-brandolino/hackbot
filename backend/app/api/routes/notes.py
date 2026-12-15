import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import Session, and_, col, or_, select

from app.api.deps import LLMDep, ProjectDep, SessionDep, llm_problem
from app.comments import comment_on
from app.llm import LLMError
from app.models import (
    Endpoint,
    Exchange,
    ExchangeContent,
    FunctionalArea,
    Message,
    Note,
    NoteAsk,
    NoteCreate,
    NoteInput,
    NoteLevel,
    NotePublic,
    NotesPublic,
    NoteStatus,
    Project,
    get_datetime_utc,
)
from app.samples import sample_parameters

# Captures of an endpoint that the AI reads: the latest of each method.
EXAMPLES = 3

router = APIRouter(prefix="/projects/{project_id}/notes", tags=["notes"])

Target = Project | FunctionalArea | Endpoint | Exchange


def _get_target(
    session: Session, project: Project, level: NoteLevel, target_id: uuid.UUID
) -> Target:
    target: Target | None
    match level:
        case NoteLevel.project:
            target = project if target_id == project.id else None
        case NoteLevel.area:
            target = session.get(FunctionalArea, target_id)
        case NoteLevel.endpoint:
            target = session.get(Endpoint, target_id)
        case NoteLevel.exchange:
            target = session.get(Exchange, target_id)
    owner = target.id if isinstance(target, Project) else target and target.project_id
    # A deleted area can be kept, so that a sync does not make it again.
    deleted = isinstance(target, FunctionalArea) and target.removed
    if target is None or owner != project.id or deleted:
        raise HTTPException(
            status_code=404, detail="This is no longer here, so it has no notes"
        )
    return target


def _describe(target: Target) -> str:
    match target:
        case Endpoint():
            return target.path
        case Exchange():
            return f"{target.method} {target.path}"
        case _:
            return target.name


def _to_public(session: Session, project: Project, notes: list[Note]) -> Any:
    ids = {note.target_id for note in notes}
    targets: list[Target] = [
        project,
        *session.exec(select(FunctionalArea).where(col(FunctionalArea.id).in_(ids))),
        *session.exec(select(Endpoint).where(col(Endpoint.id).in_(ids))),
        *session.exec(select(Exchange).where(col(Exchange.id).in_(ids))),
    ]
    described = {target.id: _describe(target) for target in targets}
    return [
        NotePublic.model_validate(
            note, update={"target": described.get(note.target_id, "")}
        )
        for note in notes
    ]


def _get_note(session: Session, project: Project, note_id: uuid.UUID) -> Note:
    note = session.get(Note, note_id)
    if not note or note.project_id != project.id:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


def _related(target: Target) -> Any:
    """Which notes to show along with those of the target."""
    on_exchange = col(Note.level) == NoteLevel.exchange
    exchanges = select(Exchange.id)
    if isinstance(target, Project):
        return col(Note.level) != NoteLevel.project
    if isinstance(target, Exchange):
        same = exchanges.where(
            Exchange.project_id == target.project_id,
            col(Exchange.dedup_key) == target.dedup_key,
            Exchange.id != target.id,
        )
        return and_(on_exchange, col(Note.target_id).in_(same))
    if isinstance(target, Endpoint):
        own = exchanges.where(Exchange.endpoint_id == target.id)
        return and_(on_exchange, col(Note.target_id).in_(own))
    endpoints = select(Endpoint.id).where(Endpoint.area_id == target.id)
    below = exchanges.where(col(Exchange.endpoint_id).in_(endpoints))
    return or_(
        and_(col(Note.level) == NoteLevel.endpoint, col(Note.target_id).in_(endpoints)),
        and_(on_exchange, col(Note.target_id).in_(below)),
    )


@router.get("/", response_model=NotesPublic)
def read_notes(
    session: SessionDep, project: ProjectDep, level: NoteLevel, target_id: uuid.UUID
) -> Any:
    """
    The notes on a project, area, endpoint or request, and on what it contains.
    """
    target = _get_target(session, project, level, target_id)
    mine = select(Note).where(Note.project_id == project.id)
    own = session.exec(
        mine.where(Note.level == level, Note.target_id == target_id).order_by(
            col(Note.created_at)
        )
    )
    related = session.exec(
        mine.where(_related(target)).order_by(col(Note.created_at).desc())
    )
    return NotesPublic(
        data=_to_public(session, project, list(own)),
        related=_to_public(session, project, list(related)),
    )


@router.post("/", response_model=NotePublic, status_code=201)
def create_note(session: SessionDep, project: ProjectDep, body: NoteCreate) -> Any:
    """
    Write a note.
    """
    _get_target(session, project, body.level, body.target_id)
    note = Note(project_id=project.id, **body.model_dump())
    session.add(note)
    session.commit()
    return _to_public(session, project, [note])[0]


def _examples(
    session: Session, target: Target
) -> list[tuple[Exchange, ExchangeContent]]:
    statement = select(Exchange, ExchangeContent).join(
        ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id
    )
    if isinstance(target, Exchange):
        return list(session.exec(statement.where(Exchange.id == target.id)))
    # A capture with a response says more than one without.
    latest = (
        select(Exchange.id)
        .join(ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id)
        .where(Exchange.endpoint_id == target.id)
        .distinct(col(Exchange.method))
        .order_by(
            col(Exchange.method),
            col(ExchangeContent.response).is_(None),
            col(Exchange.position).desc(),
        )
    )
    return list(
        session.exec(
            statement.where(col(Exchange.id).in_(latest))
            .order_by(col(Exchange.position).desc())
            .limit(EXAMPLES)
        )
    )


@router.post("/ask", response_model=NotePublic, status_code=201)
def ask(session: SessionDep, project: ProjectDep, llm: LLMDep, body: NoteAsk) -> Any:
    """
    Ask the AI to comment on an endpoint or a request. The answer is kept as a
    suggestion.
    """
    target = _get_target(session, project, body.level, body.target_id)
    if not isinstance(target, Endpoint | Exchange):
        raise HTTPException(
            status_code=422, detail="Ask about an endpoint or a request"
        )
    captured = _examples(session, target)
    if not captured:
        raise HTTPException(
            status_code=409, detail="No request was captured here: nothing to read"
        )
    endpoint = None
    if isinstance(target, Endpoint):
        requests = [(e.path, content.request) for e, content in captured]
        address = f"{target.host}{target.path}"
        endpoint = (address, sample_parameters(target.path, requests))
    rules, question = project.program_rules, body.question.strip()
    session.expunge_all()
    session.rollback()  # frees the connection during the slow call
    try:
        comment = comment_on(llm, rules, question, captured, endpoint)
    except LLMError as error:
        raise llm_problem(error) from error

    # A sync may have merged the endpoint into another in the meantime.
    project = session.get_one(Project, project.id)
    _get_target(session, project, body.level, body.target_id)
    quoted = "".join(f"> {line}\n" for line in question.splitlines())
    note = Note(
        project_id=project.id,
        level=body.level,
        target_id=body.target_id,
        body=f"{quoted}\n{comment.text}" if quoted else comment.text,
        author=llm.model,
        status=NoteStatus.suggestion,
        left_out=comment.left_out,
    )
    session.add(note)
    session.commit()
    return _to_public(session, project, [note])[0]


@router.post("/{note_id}/promote", response_model=NotePublic)
def promote_note(session: SessionDep, project: ProjectDep, note_id: uuid.UUID) -> Any:
    """
    Turn a suggestion into a confirmed note. Its author stays the model.
    """
    note = _get_note(session, project, note_id)
    note.status = NoteStatus.confirmed
    session.add(note)
    session.commit()
    return _to_public(session, project, [note])[0]


@router.put("/{note_id}", response_model=NotePublic)
def edit_note(
    session: SessionDep, project: ProjectDep, note_id: uuid.UUID, body: NoteInput
) -> Any:
    """
    Change the text of a note.
    """
    note = _get_note(session, project, note_id)
    if note.status == NoteStatus.suggestion:
        raise HTTPException(status_code=409, detail="Confirm the suggestion first")
    if note.body != body.body:
        note.body = body.body
        note.edited_at = get_datetime_utc()
        session.add(note)
        session.commit()
    return _to_public(session, project, [note])[0]


@router.delete("/{note_id}", response_model=Message)
def delete_note(session: SessionDep, project: ProjectDep, note_id: uuid.UUID) -> Any:
    """
    Delete a note for good, or dismiss a suggestion.
    """
    session.delete(_get_note(session, project, note_id))
    session.commit()
    return Message(message="Note deleted")
