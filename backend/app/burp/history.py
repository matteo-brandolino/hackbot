"""What the app knows of Burp's proxy history, whoever supplies it."""

from dataclasses import dataclass
from datetime import datetime


class BurpError(Exception):
    """Burp answered, but not with something usable."""


class BurpUnreachable(BurpError):
    """Nothing is listening at the configured address."""


class BurpDenied(BurpError):
    """The user declined the request in Burp."""


@dataclass(frozen=True)
class Origin:
    """Where and when an item was captured. The official server omits it."""

    # Burp numbers items within one of its projects: only together with the time
    # does the number identify an item.
    id: int
    time: datetime
    host: str
    port: int
    secure: bool

    @property
    def authority(self) -> str:
        """Host as in a Host header: the port only when it is not the usual one."""
        usual = 443 if self.secure else 80
        return self.host if self.port == usual else f"{self.host}:{self.port}"


@dataclass(frozen=True)
class HistoryItem:
    request: bytes
    response: bytes | None
    comment: str = ""
    # The source cut the message.
    request_truncated: bool = False
    response_truncated: bool = False
    origin: Origin | None = None
