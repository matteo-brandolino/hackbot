"""Store Burp's proxy history in a project.

The same exchange can arrive more than once: from our extension, whole and with
Burp's number, or from the official MCP server, cut and anonymous. It is stored
once, in the most complete form seen.
"""

import hashlib
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from itertools import batched
from typing import Any

from sqlmodel import Session, col, func, select

from app.burp.extension import ExtensionClient
from app.burp.history import HistoryItem, Origin
from app.burp.mcp import TRUNCATED, McpClient
from app.http_message import head_text, summarize_request, summarize_response
from app.models import (
    BurpSource,
    Exchange,
    ExchangeContent,
    Project,
    SyncResult,
)

# Items asked for at once, and bytes kept in memory before saving them.
_BATCH = 500
_SAVE_AT = 16 * 1024 * 1024
# An item from the MCP server has at most 5,000 characters, of 4 bytes at most.
_MCP_ITEM_BYTES = 20_000
_NOT_ASCII = bytes(range(128, 256))


class ProjectGone(Exception):
    """The project was deleted while Burp was answering."""


@dataclass
class Stored:
    added: int = 0
    completed: int = 0


def _printable(text: str) -> str:
    """Text columns refuse NUL and lone surrogates."""
    return text.replace("\x00", "�").encode(errors="replace").decode()


def _digest(request: bytes, response: bytes | None) -> bytes:
    size = len(request).to_bytes(8)
    return hashlib.sha256(size + request + (response or b"")).digest()


def _path_hash(path: str) -> bytes:
    return hashlib.sha256(path.encode()).digest()


def _authority(origin: Origin) -> str:
    """Host as in a Host header: the port only when it is not the usual one."""
    usual = 443 if origin.secure else 80
    return origin.host if origin.port == usual else f"{origin.host}:{origin.port}"


def _facts(item: HistoryItem) -> dict[str, Any]:
    """The columns of the record that derive from the item."""
    summary = summarize_request(head_text(item.request))
    status, media_type = summarize_response(head_text(item.response or b""))
    path = _printable(summary.path)
    facts: dict[str, Any] = {
        "method": _printable(summary.method),
        "host": _printable(summary.host),
        "path": path,
        "path_hash": _path_hash(path),
        "status": status,
        "media_type": _printable(media_type),
        "request_truncated": item.request_truncated,
        "response_truncated": item.response_truncated,
        "comment": _printable(item.comment),
        "digest": _digest(item.request, item.response),
    }
    if item.origin:
        facts |= {
            "host": _printable(_authority(item.origin).lower()),
            "burp_id": item.origin.id,
            "captured_at": item.origin.time,
            "secure": item.origin.secure,
        }
    return facts


def _part_of(part: bytes, cut: bool, whole: bytes) -> bool:
    """Whether `part`, from the MCP server, is this message, whole or its start.

    That server turns bytes into text, so only ASCII is compared. Its version of
    a message is never shorter in bytes, hence the slice.
    """
    if not cut and len(whole) > len(part):
        return False
    if cut:
        part = part.removesuffix(TRUNCATED.encode())
    text = part.translate(None, _NOT_ASCII)
    start = whole[: len(part)].translate(None, _NOT_ASCII)
    return start.startswith(text) if cut else start == text


def _same_exchange(
    partial: HistoryItem, request: bytes, response: bytes | None
) -> bool:
    if not _part_of(partial.request, partial.request_truncated, request):
        return False
    if partial.response is None:
        return True  # it had not arrived yet
    return response is not None and _part_of(
        partial.response, partial.response_truncated, response
    )


def _lock(session: Session, project_id: uuid.UUID) -> None:
    """Two syncs at once would both see the same items as missing."""
    lock = select(Project.id).where(Project.id == project_id).with_for_update()
    if session.exec(lock).first() is None:
        raise ProjectGone


def _append(
    session: Session, project_id: uuid.UUID, items: Iterable[HistoryItem]
) -> int:
    last = session.exec(
        select(func.max(Exchange.position)).where(
            col(Exchange.project_id) == project_id
        )
    ).one()
    position = 0 if last is None else last + 1
    exchanges: list[Exchange] = []
    contents: list[ExchangeContent] = []
    for item in items:
        exchange = Exchange(
            project_id=project_id,
            position=position + len(exchanges),
            **_facts(item),
        )
        exchanges.append(exchange)
        contents.append(
            ExchangeContent(
                exchange_id=exchange.id, request=item.request, response=item.response
            )
        )
    session.add_all(exchanges)
    session.flush()  # the contents point to these rows
    session.add_all(contents)
    return len(exchanges)


def _paths(items: Iterable[HistoryItem]) -> dict[bytes, list[HistoryItem]]:
    grouped: dict[bytes, list[HistoryItem]] = defaultdict(list)
    for item in items:
        path = _printable(summarize_request(head_text(item.request)).path)
        grouped[_path_hash(path)].append(item)
    return grouped


# --- From the official MCP server ------------------------------------------


def store_mcp_history(
    session: Session, project_id: uuid.UUID, items: list[HistoryItem]
) -> Stored:
    """Add the items the project does not have yet.

    The history is read whole every time. Two identical items are two captures,
    so what counts is how many of each are missing, not whether one is present.
    """
    _lock(session, project_id)
    stored: dict[bytes, list[uuid.UUID]] = defaultdict(list)
    for digest, exchange_id in session.exec(
        select(Exchange.digest, Exchange.id).where(Exchange.project_id == project_id)
    ):
        stored[digest].append(exchange_id)

    taken: set[uuid.UUID] = set()
    unseen: list[HistoryItem] = []
    for item in items:
        same = stored[_digest(item.request, item.response)]
        if same:
            taken.add(same.pop())
        else:
            unseen.append(item)

    whole = _in_whole_form(session, project_id, unseen, taken)
    added = _append(session, project_id, (i for i in unseen if id(i) not in whole))
    session.commit()
    return Stored(added=added)


def _in_whole_form(
    session: Session,
    project_id: uuid.UUID,
    items: list[HistoryItem],
    taken: set[uuid.UUID],
) -> set[int]:
    """The items, by `id()`, that our extension already brought in full."""
    found: set[int] = set()
    for paths in batched(_paths(items).items(), _BATCH, strict=False):
        by_path = dict(paths)
        rows = session.exec(
            select(
                Exchange.id,
                Exchange.path_hash,
                # One byte more than an item can have: "longer" stays visible.
                func.substring(ExchangeContent.request, 1, _MCP_ITEM_BYTES + 1),
                func.substring(ExchangeContent.response, 1, _MCP_ITEM_BYTES + 1),
            )
            .join(ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id)
            .where(Exchange.project_id == project_id)
            .where(col(Exchange.burp_id).is_not(None))
            .where(col(Exchange.path_hash).in_(by_path))
            .order_by(col(Exchange.position))
        )
        for exchange_id, path_hash, request, response in rows:
            if exchange_id in taken:
                continue
            for item in by_path[path_hash]:
                if id(item) not in found and _same_exchange(item, request, response):
                    found.add(id(item))
                    break
    return found


# --- From our extension ----------------------------------------------------


def _missing(
    session: Session, project_id: uuid.UUID, burp: ExtensionClient
) -> tuple[int, list[int]]:
    """How many items Burp has, and the ids of those to ask for."""
    index = burp.index()
    rows = session.exec(
        select(
            Exchange.burp_id,
            Exchange.captured_at,
            col(ExchangeContent.response).is_(None),
        )
        .join(ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id)
        .where(Exchange.project_id == project_id)
        .where(col(Exchange.burp_id).is_not(None))
    )
    unanswered = {(burp_id, time): waiting for burp_id, time, waiting in rows}
    session.commit()  # frees the connection while Burp sends the items
    wanted = [
        entry.id
        for entry in index
        if (waiting := unanswered.get((entry.id, entry.time))) is None
        or (waiting and entry.has_response)
    ]
    return len(index), sorted(wanted)


def store_items(
    session: Session, project_id: uuid.UUID, items: list[HistoryItem]
) -> Stored:
    """Add whole items, or complete what the project has of them."""
    _lock(session, project_id)
    result = Stored()
    rows = session.exec(
        select(Exchange, ExchangeContent)
        .join(ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id)
        .where(Exchange.project_id == project_id)
        .where(col(Exchange.burp_id).in_([i.origin.id for i in items if i.origin]))
    )
    known: dict[tuple[int | None, datetime | None], tuple[Exchange, ExchangeContent]]
    known = {(e.burp_id, e.captured_at): (e, content) for e, content in rows}

    unseen: list[HistoryItem] = []
    for item in items:
        assert item.origin
        row = known.get((item.origin.id, item.origin.time))
        if row is None:
            unseen.append(item)
        elif row[1].response is None and item.response is not None:
            _complete(*row, item)
            result.completed += 1

    completed = _complete_partial(session, project_id, unseen)
    result.completed += len(completed)
    result.added = _append(
        session, project_id, (i for i in unseen if id(i) not in completed)
    )
    session.commit()
    return result


def _complete(exchange: Exchange, content: ExchangeContent, item: HistoryItem) -> None:
    exchange.sqlmodel_update(_facts(item))
    content.request = item.request
    content.response = item.response


def _complete_partial(
    session: Session, project_id: uuid.UUID, items: list[HistoryItem]
) -> set[int]:
    """Replace what the MCP server brought with the whole items, by `id()`."""
    by_path = _paths(items)
    rows = session.exec(
        select(Exchange, ExchangeContent)
        .join(ExchangeContent, col(ExchangeContent.exchange_id) == Exchange.id)
        .where(Exchange.project_id == project_id)
        .where(col(Exchange.burp_id).is_(None))
        .where(col(Exchange.path_hash).in_(by_path))
        # One without a response matches any answer: the others choose first.
        .order_by(col(ExchangeContent.response).is_(None), col(Exchange.position))
    ).all()
    done: set[int] = set()
    for exchange, content in rows:
        partial = HistoryItem(
            request=content.request,
            response=content.response,
            request_truncated=exchange.request_truncated,
            response_truncated=exchange.response_truncated,
        )
        for item in by_path[exchange.path_hash]:
            if id(item) not in done and _same_exchange(
                partial, item.request, item.response
            ):
                _complete(exchange, content, item)
                done.add(id(item))
                break
    return done


# ---------------------------------------------------------------------------


def sync(
    session: Session, project_id: uuid.UUID, burp: ExtensionClient | McpClient
) -> SyncResult:
    """Bring the project up to date with Burp. Blocks until Burp approves."""
    if isinstance(burp, McpClient):
        history = burp.history()
        stored = store_mcp_history(session, project_id, history.items)
        return SyncResult(
            source=BurpSource.mcp,
            received=len(history.items) + history.unreadable,
            added=stored.added,
            completed=stored.completed,
            unreadable=history.unreadable,
        )

    received, wanted = _missing(session, project_id, burp)
    total: Counter[str] = Counter()

    pending: list[HistoryItem] = []

    def save() -> None:
        items = pending.copy()
        pending.clear()
        stored = store_items(session, project_id, items)
        total.update(added=stored.added, completed=stored.completed)

    for ids in batched(wanted, _BATCH, strict=False):
        size = 0
        try:
            for item in burp.items(ids):
                pending.append(item)
                size += len(item.request) + len(item.response or b"")
                if size >= _SAVE_AT:
                    save()
                    size = 0
        finally:
            # Also when Burp stops half way: the next sync goes on from there.
            if pending:
                save()
    return SyncResult(
        source=BurpSource.extension,
        received=received,
        added=total["added"],
        completed=total["completed"],
        unreadable=0,
    )
