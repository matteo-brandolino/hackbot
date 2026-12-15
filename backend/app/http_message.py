"""Read the few facts a list needs from a raw HTTP message. Never raises:
captured traffic can be malformed or cut short."""

import codecs
import re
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


_BINARY = re.compile(rb"[\x00-\x08\x0e-\x1f]")


def head_text(raw: bytes) -> str:
    """The start line and headers, with some body: enough for a summary."""
    return raw[:65536].decode(errors="replace")


def readable(raw: bytes, *, cut: bool) -> tuple[str, int | None]:
    """The message as text. If its body is not text, the head and the body's size."""
    head, separator, body = raw.partition(b"\r\n\r\n")
    top = (head + separator).decode(errors="replace")
    if not body:
        return top, None
    _, headers = _head(top)
    charset = re.search(r"charset=\"?([\w-]+)", headers.get("content-type", ""))
    for name in (charset[1] if charset else "utf-8", "utf-8"):
        try:
            # A message cut inside a character is still text.
            decoder = codecs.getincrementaldecoder(name)()
            return top + decoder.decode(body, final=not cut), None
        except LookupError, ValueError:
            pass
    if _BINARY.search(body):
        return top, len(body)
    return top + body.decode("latin-1"), None


_MEDIA = re.compile(r"(image|font|audio|video)/|application/(x-)?font")


def split_media(raw: bytes, media_type: str) -> tuple[bytes, int | None]:
    """A response without its body, and the body's size, if it is only media.

    SVG is kept, since it can hold scripts. So is a body that does not look like
    what it claims to be: text served as an image is worth a look.
    """
    head, separator, body = raw.partition(b"\r\n\r\n")
    if not body or "svg" in media_type or not _MEDIA.match(media_type):
        return raw, None
    if body.lstrip()[:1] == b"<" or not _BINARY.search(body):
        return raw, None
    return head + separator, len(body)


def summarize_response(raw: str) -> tuple[int | None, str]:
    """Status code and media type."""
    start, headers = _head(raw)
    words = start.split(" ", 2)
    status = int(words[1]) if len(words) > 1 and words[1].isdecimal() else None
    media_type = headers.get("content-type", "").partition(";")[0].strip().lower()
    return status, media_type
