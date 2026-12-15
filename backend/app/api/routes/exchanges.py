import uuid
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from sqlmodel import col, func, select

from app import ingest
from app.api.deps import BurpDep, ProjectDep, SessionDep
from app.burp.history import BurpDenied, BurpError, BurpUnreachable
from app.http_message import readable
from app.models import (
    Exchange,
    ExchangeContent,
    ExchangeDetail,
    ExchangesPublic,
    ExchangeSummary,
    SyncResult,
)

router = APIRouter(prefix="/projects/{project_id}/exchanges", tags=["exchanges"])


@router.post("/sync", response_model=SyncResult)
def sync(session: SessionDep, project: ProjectDep, burp: BurpDep) -> Any:
    """
    Import Burp's proxy history into the project, skipping what it already has.

    Waits for as long as Burp's approval dialog stays open.
    """
    project_id = project.id
    # Frees the database connection during the wait.
    session.commit()
    try:
        return ingest.sync(session, project_id, burp.connect())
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
) -> Any:
    """
    List exchanges, newest first, without their content.
    """
    mine = col(Exchange.project_id) == project.id
    count = session.exec(select(func.count()).select_from(Exchange).where(mine)).one()
    statement = (
        select(Exchange)
        .where(mine)
        .order_by(col(Exchange.position).desc())
        .offset(offset)
        .limit(limit)
    )
    data = [ExchangeSummary.model_validate(row) for row in session.exec(statement)]
    return ExchangesPublic(data=data, count=count)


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
    return ExchangeDetail.model_validate(
        exchange,
        update={
            "request": request,
            "response": response,
            "request_binary_size": request_size,
            "response_binary_size": response_size,
        },
    )
