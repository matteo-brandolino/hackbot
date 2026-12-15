"""Where notes are, and how they follow what they are about."""

import uuid
from collections import Counter

from sqlmodel import Session, col, func, select, update

from app.models import Exchange, Note, NoteLevel


def targets_with_notes(
    session: Session, project_id: uuid.UUID, level: NoteLevel
) -> set[uuid.UUID]:
    return set(count_notes(session, project_id, level))


def move_notes(session: Session, old: uuid.UUID, new: uuid.UUID) -> None:
    """Between two targets of the same level, before `old` goes away."""
    session.exec(update(Note).where(col(Note.target_id) == old).values(target_id=new))


def count_notes(
    session: Session, project_id: uuid.UUID, level: NoteLevel
) -> Counter[uuid.UUID]:
    rows = session.exec(
        select(Note.target_id, func.count())
        .where(Note.project_id == project_id, Note.level == level)
        .group_by(col(Note.target_id))
    )
    return Counter(dict(rows.all()))


def count_endpoint_notes(session: Session, project_id: uuid.UUID) -> Counter[uuid.UUID]:
    """Those on each endpoint and on its requests."""
    rows = session.exec(
        select(Exchange.endpoint_id, func.count())
        .join(Note, col(Note.target_id) == Exchange.id)
        .where(Note.project_id == project_id, Note.level == NoteLevel.exchange)
        .where(col(Exchange.endpoint_id).is_not(None))
        .group_by(col(Exchange.endpoint_id))
    )
    on_requests = Counter({key: count for key, count in rows if key})
    return on_requests + count_notes(session, project_id, NoteLevel.endpoint)


def count_request_notes(session: Session, project_id: uuid.UUID) -> Counter[bytes]:
    """By `dedup_key`: the list shows one capture, the note can be on another."""
    rows = session.exec(
        select(Exchange.dedup_key, func.count())
        .join(Note, col(Note.target_id) == Exchange.id)
        .where(Note.project_id == project_id, Note.level == NoteLevel.exchange)
        .group_by(col(Exchange.dedup_key))
    )
    return Counter(dict(rows.all()))
