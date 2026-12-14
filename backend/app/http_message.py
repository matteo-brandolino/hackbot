"""Read the few facts a list needs from a raw HTTP message. Never raises:
captured traffic can be malformed or cut short."""

from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class RequestSummary:
    method: str
    host: str
    path: str  # with the query string


def _head(raw: str) -> tuple[str, dict[str, str]]:
    start, *lines = raw.replace("\r\n", "\n").split("\n\n", 1)[0].split("\n")
    headers: dict[str, str] = {}
    for line in lines:
        name, colon, value = line.partition(":")
        if colon:
            headers.setdefault(name.strip().lower(), value.strip())
    return start, headers


def summarize_request(raw: str) -> RequestSummary:
    start, headers = _head(raw)
    method, _, rest = start.partition(" ")
    target, _, _version = rest.rpartition(" ")
    path, host = target or rest, headers.get("host", "")
    if path.lower().startswith(("http://", "https://")):
        try:
            parts = urlsplit(path)
        except ValueError:
            pass
        else:
            host = host or parts.netloc
            path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    return RequestSummary(method=method, host=host.lower(), path=path)


def summarize_response(raw: str) -> tuple[int | None, str]:
    """Status code and media type."""
    start, headers = _head(raw)
    words = start.split(" ", 2)
    status = int(words[1]) if len(words) > 1 and words[1].isdecimal() else None
    media_type = headers.get("content-type", "").partition(";")[0].strip().lower()
    return status, media_type
