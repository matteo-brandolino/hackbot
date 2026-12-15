import uuid
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from sqlmodel import and_, col, func, select

from app import ingest
from app.api.deps import BurpDep, ProjectDep, SessionDep
from app.burp.history import BurpDenied, BurpError, BurpUnreachable
from app.http_message import readable
from app.models import (
    Capture,
    Exchange,
    ExchangeContent,
    ExchangeDetail,
    ExchangesPublic,
    ExchangeSummary,
    NoteStatus,
    SyncResult,
)
from app.notes import count_request_notes

# Captures of one request listed with it: polling can make thousands.
MAX_CAPTURES = 100

router = APIRouter(prefix="/projects/{project_id}/exchanges", tags=["exchanges"])


@router.post("/sync", response_model=SyncResult)
def sync(session: SessionDep, project: ProjectDep, burp: BurpDep) -> Any:
    """
    Import Burp's proxy history into the project, skipping what it already has.

    Waits for as long as Burp's approval dialog stays open.
    """
    try:
        return ingest.sync(session, project.id, burp.connect())
    except BurpUnreachable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except BurpDenied as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except BurpError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except ingest.ProjectGone as error:
        raise HTTPException(status_code=404, detail="Project not found") from error


@router.get("/", response_model=ExchangesPublic)
def read_exchanges(
    session: SessionDep,
    project: ProjectDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    hidden: bool = False,
    endpoint_id: uuid.UUID | None = None,
) -> Any:
    """
    List requests, newest first, without their content.

    A request captured several times is listed once, as its latest capture.
    `hidden` lists those the filter or the scope excludes, in place of the others.
    `endpoint_id` lists those of one endpoint of the map, whatever their scope.
    """
    mine = col(Exchange.project_id) == project.id
    excluded = col(Exchange.excluded_by).is_not(None)
    if endpoint_id:
        shown = and_(mine, col(Exchange.endpoint_id) == endpoint_id)
    else:
        shown = and_(mine, excluded if hidden else ~excluded)
    same = col(Exchange.dedup_key)
    latest = (
        select(
            col(Exchange.id).label("id"),
            func.count().over(partition_by=same).label("hits"),
            func.row_number()
            .over(partition_by=same, order_by=col(Exchange.position).desc())
            .label("age"),
        )
        .where(shown)
        .subquery()
    )
    rows = session.exec(
        select(Exchange, latest.c.hits)
        .join(latest, latest.c.id == Exchange.id)
        .where(latest.c.age == 1)
        .order_by(col(Exchange.position).desc())
        .offset(offset)
        .limit(limit)
    )
    notes = count_request_notes(session, project.id)
    suggested = count_request_notes(session, project.id, NoteStatus.suggestion)
    data = [
        ExchangeSummary.model_validate(
            exchange,
            update={
                "hits": hits,
                "notes": notes[exchange.dedup_key],
                "suggested_notes": suggested[exchange.dedup_key],
            },
        )
        for exchange, hits in rows
    ]
    count = session.exec(select(func.count(func.distinct(same))).where(shown)).one()
    hidden_count = session.exec(
        select(func.count()).select_from(Exchange).where(mine, excluded)
    ).one()
    return ExchangesPublic(data=data, count=count, hidden=hidden_count)


@router.get("/{exchange_id}", response_model=ExchangeDetail)
def read_exchange(
    session: SessionDep, project: ProjectDep, exchange_id: uuid.UUID
) -> Any:
    """
    One exchange with its raw request and response.
    """
    exchange = session.get(Exchange, exchange_id)
    content = session.get(ExchangeContent, exchange_id)
    if not exchange or not content or exchange.project_id != project.id:
        raise HTTPException(status_code=404, detail="Exchange not found")
    request, request_size = readable(content.request, cut=exchange.request_truncated)
    response, response_size = None, None
    if content.response is not None:
        response, response_size = readable(
            content.response, cut=exchange.response_truncated
        )
    same_request = and_(
        col(Exchange.project_id) == project.id,
        col(Exchange.dedup_key) == exchange.dedup_key,
    )
    hits = session.exec(
        select(func.count()).select_from(Exchange).where(same_request)
    ).one()
    captures = session.exec(
        select(Exchange)
        .where(same_request)
        .order_by(col(Exchange.position).desc())
        .limit(MAX_CAPTURES)
    )
    notes = count_request_notes(session, project.id)
    suggested = count_request_notes(session, project.id, NoteStatus.suggestion)
    return ExchangeDetail.model_validate(
        exchange,
        update={
            "hits": hits,
            "notes": notes[exchange.dedup_key],
            "suggested_notes": suggested[exchange.dedup_key],
            "captures": [
                Capture(id=c.id, status=c.status, time=c.captured_at or c.synced_at)
                for c in captures
            ],
            "request": request,
            "response": response,
            "request_binary_size": request_size,
            "response_binary_size": response_size,
        },
    )
