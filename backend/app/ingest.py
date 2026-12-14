"""Store Burp history items in a project."""

import hashlib
import uuid
from collections import Counter

from sqlmodel import Session, col, func, select

from app.burp import HistoryItem
from app.http_message import summarize_request, summarize_response
from app.models import Exchange, ExchangeContent, Project


class ProjectGone(Exception):
    """The project was deleted while Burp was answering."""


def _encode(text: str) -> bytes:
    return text.encode("utf-8", errors="replace")


def _printable(text: str) -> str:
    """Text columns refuse NUL and lone surrogates."""
    return _encode(text.replace("\x00", "�")).decode()


def _digest(request: bytes, response: bytes | None) -> bytes:
    size = len(request).to_bytes(8)
    return hashlib.sha256(size + request + (response or b"")).digest()


def store_history(
    session: Session, project_id: uuid.UUID, items: list[HistoryItem]
) -> int:
    """Add the items the project does not have yet; return how many.

    The history is read whole every time. Two identical items are two captures,
    so what counts is how many of each are missing, not whether one is present.
    """
    # Two syncs at once would both see the same items as missing.
    lock = select(Project.id).where(Project.id == project_id).with_for_update()
    if session.exec(lock).first() is None:
        raise ProjectGone
    stored = Counter(
        session.exec(select(Exchange.digest).where(Exchange.project_id == project_id))
    )
    last = session.exec(
        select(func.max(Exchange.position)).where(
            col(Exchange.project_id) == project_id
        )
    ).one()
    position = 0 if last is None else last + 1

    exchanges: list[Exchange] = []
    contents: list[ExchangeContent] = []
    for item in items:
        request = _encode(item.request)
        response = None if item.response is None else _encode(item.response)
        digest = _digest(request, response)
        if stored[digest]:
            stored[digest] -= 1
            continue
        summary = summarize_request(item.request)
        status, media_type = summarize_response(item.response or "")
        exchange = Exchange(
            project_id=project_id,
            position=position + len(exchanges),
            method=_printable(summary.method),
            host=_printable(summary.host),
            path=_printable(summary.path),
            status=status,
            media_type=_printable(media_type),
            request_truncated=item.request_truncated,
            response_truncated=item.response_truncated,
            comment=_printable(item.comment),
            digest=digest,
        )
        exchanges.append(exchange)
        contents.append(
            ExchangeContent(exchange_id=exchange.id, request=request, response=response)
        )
    session.add_all(exchanges)
    session.flush()  # the contents point to these rows
    session.add_all(contents)
    session.commit()
    return len(exchanges)
