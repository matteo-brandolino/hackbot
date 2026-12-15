"""Scope patterns: parsing and matching. Pure functions, no I/O.

A pattern is a host, a host with a path, or a path alone:
`api.example.com`, `*.example.com`, `10.0.0.0/24`, `example.com/app`, `/admin/*`.

- `*.example.com` covers subdomains at any depth, not `example.com` itself.
- A path covers everything below it: `/admin` and `/admin/*` are equivalent.
- A path without a host applies to every in-scope host.
- Exclusions beat inclusions; whatever is not listed is out of scope.
"""

import ipaddress
import posixpath
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import unquote, urlsplit

from app.models import Classification, ScopeRuleBase, Verdict

_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)
_LABEL = re.compile(r"^[a-z0-9_*](?:[a-z0-9_*-]*[a-z0-9_*])?$")
_DEFAULT_PORTS = {"http": 80, "https": 443, "ws": 80, "wss": 443}

Network = ipaddress.IPv4Network | ipaddress.IPv6Network


class InvalidPattern(ValueError):
    pass


@dataclass(frozen=True)
class Pattern:
    host: str | None
    port: int | None
    path: str | None
    network: Network | None = None

    def __str__(self) -> str:
        if self.network:
            return str(self.network)
        port = f":{self.port}" if self.port else ""
        return f"{self.host or ''}{port}{self.path or ''}"

    def matches_host(self, host: str, port: int | None) -> bool:
        if self.network:
            try:
                return ipaddress.ip_address(host) in self.network
            except ValueError:
                return False
        if self.host is None or (self.port is not None and self.port != port):
            return False
        prefix, rest = "", self.host
        if rest.startswith("*."):
            prefix, rest = r"(?:[^.]+\.)+", rest[2:]
        body = re.escape(rest).replace(r"\*", "[^.]*")
        return re.fullmatch(prefix + body, host) is not None

    def matches_path(self, path: str) -> bool:
        if self.path is None:
            return True
        base = re.sub(r"(?:/\*?)+$", "", self.path.casefold())
        body = re.escape(base).replace(r"\*", ".*")
        return re.fullmatch(f"{body}(?:/.*)?", path.casefold()) is not None


@lru_cache(maxsize=4096)  # a filter evaluates the same patterns on every request
def parse_pattern(raw: str) -> Pattern:
    text = raw.strip()
    if not text or re.search(r"\s", text):
        raise InvalidPattern(raw)

    if text.startswith("/"):
        if not text.strip("/*"):
            raise InvalidPattern(raw)
        return Pattern(host=None, port=None, path=text)

    if re.fullmatch(r"[\d.]+/\d{1,2}", text):
        try:
            network = ipaddress.ip_network(text, strict=False)
        except ValueError as error:
            raise InvalidPattern(raw) from error
        return Pattern(host=None, port=None, path=None, network=network)

    text = _SCHEME.sub("", text)
    authority, slash, rest = text.partition("/")
    host, _, port_text = authority.partition(":")
    host = host.lower().rstrip(".")
    if port_text and not (port_text.isdecimal() and 0 < int(port_text) < 65536):
        raise InvalidPattern(raw)

    labels = host.split(".")
    if not all(_LABEL.match(label) for label in labels):
        raise InvalidPattern(raw)
    # `*`, `*.*` and `*.com` would put most of the internet in scope.
    literal = [label for label in labels if "*" not in label]
    if not literal or (len(labels) == 2 and labels[0] == "*"):
        raise InvalidPattern(raw)

    path = f"/{rest}" if slash and rest.strip("/*") else None
    return Pattern(host=host, port=int(port_text) if port_text else None, path=path)


def _split_url(url: str) -> tuple[str, int | None, str]:
    """Host, effective port and normalized path of a concrete URL."""
    parts = urlsplit(url if _SCHEME.match(url) else f"https://{url}")
    if not parts.hostname:
        raise ValueError("URL has no host")
    path = posixpath.normpath("/" + unquote(parts.path).lstrip("/"))
    port = parts.port or _DEFAULT_PORTS.get(parts.scheme)
    return parts.hostname.rstrip("."), port, path


def evaluate(rules: Sequence[ScopeRuleBase], url: str) -> tuple[Verdict, str | None]:
    """Verdict for a URL against a *confirmed* scope, and the deciding pattern.

    Raises ValueError when `url` is not a URL.
    """
    host, port, path = _split_url(url)
    included: list[Pattern] = []
    for rule in rules:
        pattern = parse_pattern(rule.pattern)
        if rule.classification == Classification.out_of_scope:
            path_only = pattern.host is None and pattern.network is None
            on_host = path_only or pattern.matches_host(host, port)
            if on_host and pattern.matches_path(path):
                return Verdict.out_of_scope, rule.pattern
        elif rule.classification == Classification.in_scope:
            included.append(pattern)

    known_host = any(pattern.matches_host(host, port) for pattern in included)
    for pattern in included:
        path_only = pattern.host is None and pattern.network is None
        on_host = known_host if path_only else pattern.matches_host(host, port)
        if on_host and pattern.matches_path(path):
            return Verdict.in_scope, str(pattern)
    return Verdict.out_of_scope, None


def is_written_in(pattern: str, text: str) -> bool:
    """Whether `pattern` is literally in `text`, as a whole and not as part of a
    longer host or path (`example.com` is not "written" in `shop.example.com`)."""
    expression = rf"(?<![\w.*@-]){re.escape(pattern)}(?![\w-]|\.\w|:\d|/[\w*])"
    return re.search(expression, text, re.IGNORECASE) is not None
