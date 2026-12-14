from typing import Any

from fastapi import APIRouter

from app.api.deps import BurpDep
from app.burp import BurpError, BurpUnreachable
from app.models import BurpState, BurpStatus

router = APIRouter(prefix="/burp", tags=["burp"])


@router.get("/status", response_model=BurpStatus)
def read_status(burp: BurpDep) -> Any:
    """
    Whether Burp's MCP server answers. Never triggers an approval in Burp.
    """
    try:
        burp.check()
    except BurpUnreachable as error:
        return BurpStatus(state=BurpState.unreachable, url=burp.url, detail=str(error))
    except BurpError as error:
        return BurpStatus(state=BurpState.error, url=burp.url, detail=str(error))
    return BurpStatus(state=BurpState.connected, url=burp.url)
