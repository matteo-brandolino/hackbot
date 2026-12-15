from typing import Any

from fastapi import APIRouter

from app.api.deps import BurpDep
from app.burp.history import BurpError, BurpUnreachable
from app.burp.mcp import McpClient
from app.models import BurpSource, BurpState, BurpStatus

router = APIRouter(prefix="/burp", tags=["burp"])


@router.get("/status", response_model=BurpStatus)
def read_status(burp: BurpDep) -> Any:
    """
    Whether Burp answers, and through what. Never triggers an approval in Burp.
    """
    try:
        source = burp.connect()
    except BurpUnreachable as error:
        return BurpStatus(state=BurpState.unreachable, detail=str(error))
    except BurpError as error:
        return BurpStatus(state=BurpState.error, detail=str(error))
    is_mcp = isinstance(source, McpClient)
    return BurpStatus(
        state=BurpState.connected,
        source=BurpSource.mcp if is_mcp else BurpSource.extension,
    )
