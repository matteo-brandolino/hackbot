"""From concrete paths to the logical ones of the map. Pure functions, no I/O.

A template is a path with placeholders: `/user/{id}`, `/static/app.{hash}.js`.

When in doubt a segment stays as it is. Two entries too many are clutter; an
endpoint swallowed by a placeholder is one the hunter never sees.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Set
from functools import lru_cache

# Host and path.
Location = tuple[str, str]

# This many siblings that look like slugs are values of one parameter.
SLUGS = 8

_UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
_SHAPES = (
    ("{id}", re.compile(r"\d+")),
    ("{uuid}", re.compile(_UUID)),
    ("{date}", re.compile(r"\d{4}-\d\d-\d\d")),
    ("{hash}", re.compile(r"(?=.*\d)(?=.*[a-fA-F])[0-9a-fA-F]{16,}")),
    ("{email}", re.compile(r"[^@%/]+(?:@|%40)[^@%/]+\.[a-zA-Z]{2,}")),
    # A prefix and a number: order-10293, usr_4471
    ("{id}", re.compile(r"[a-zA-Z]{1,12}[-_]\d{3,}")),
    # JWT, and what else is long and mixes capitals, small letters and digits
    ("{token}", re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]*")),
    ("{token}", re.compile(r"(?=.*\d)(?=.*[a-z])(?=.*[A-Z])[\w-]{20,}")),
)
_FILE = re.compile(r"(.+)(\.[a-zA-Z][a-zA-Z0-9]{0,4})")
# The fingerprint of a build: main.4f3a9c2b.js, chunk-1a2b3c4d5e.js
_BUILD = re.compile(r"([.-])(?=[a-f]*\d)(?=\d*[a-f])[0-9a-f]{8,}(?=\.)")
_SESSION = re.compile(r";jsessionid=[^/]*", re.IGNORECASE)
_PLACEHOLDER = re.compile(r"\{[^{}/]*\}")

# Segments that say how an API is served, not what it is about.
_GENERIC = re.compile(r"api|rest|v\d+(\.\d+)?|[a-z]{2}-[a-zA-Z]{2}", re.IGNORECASE)


# Where static files are grouped. No segment of a path can be equal to this.
STATIC = "/static"
_STATIC_FILE = re.compile(
    r".+\.(m?js|map|css|svg|png|jpe?g|gif|webp|avif|ico|bmp"
    r"|woff2?|ttf|otf|eot|mp[34]|webm|ogg|wav)",
    re.IGNORECASE,
)
# `?v=3`, `?1699999999`: there to get past caches, not read by anyone.
_VERSION = re.compile(r"((v|ver|version|rev|hash|h|t|ts|_)=)?[\w.-]*", re.IGNORECASE)


def is_static(method: str, path: str) -> bool:
    """A file that is only read. One that takes parameters is an endpoint."""
    path, _, query = path.partition("?")
    return (
        method in ("GET", "HEAD")
        and _STATIC_FILE.fullmatch(path) is not None
        and _VERSION.fullmatch(query) is not None
    )


def without_query(path: str) -> str:
    return path.partition("?")[0].partition("#")[0]


def _segments(path: str) -> list[str]:
    return [s for s in _SESSION.sub("", without_query(path)).split("/") if s]


def _shape(segment: str) -> str:
    for name, pattern in _SHAPES:
        if pattern.fullmatch(segment):
            return name
    if file := _FILE.fullmatch(segment):
        stem, extension = file.groups()
        for name, pattern in _SHAPES:
            if name != "{email}" and pattern.fullmatch(stem):
                return name + extension
    return _BUILD.sub(r"\1{hash}", segment)


def _is_slug(segment: str) -> bool:
    """`red-shoe-42`, not `search` nor `reset-password`."""
    if "{" in segment or _FILE.fullmatch(segment):
        return False
    return any(c.isdigit() for c in segment) or len(re.findall("[-_]", segment)) > 1


def templates(locations: Iterable[Location]) -> dict[Location, str]:
    """The template of each path, looking at all of them together."""
    found = {
        (host, path): [_shape(segment) for segment in _segments(path)]
        for host, path in set(locations)
    }
    for depth in range(max(map(len, found.values()), default=0)):
        siblings: dict[tuple[str, ...], set[str]] = defaultdict(set)
        for (host, _), segments in found.items():
            if len(segments) > depth and _is_slug(segments[depth]):
                siblings[host, *segments[:depth]].add(segments[depth])
        # Parents at this depth are final: the levels above are done.
        for (host, _), segments in found.items():
            if len(segments) > depth and _is_slug(segments[depth]):
                if len(siblings[host, *segments[:depth]]) >= SLUGS:
                    segments[depth] = "{slug}"
    return {location: "/" + "/".join(s) for location, s in found.items()}


class InvalidTemplate(ValueError):
    pass


def parse_template(raw: str) -> str:
    """A template written by hand, in the form used everywhere else."""
    text = raw.strip()
    if not text.startswith("/") or re.search(r"[\s?#\x00]", text):
        raise InvalidTemplate("Write a path such as /users/{id}, without the query")
    if re.search(r"[{}]", _PLACEHOLDER.sub("", text)) or "{}" in text:
        raise InvalidTemplate("Write each parameter as a name in braces: {id}")
    return "/" + "/".join(s for s in text.split("/") if s)


@lru_cache(maxsize=4096)
def _compiled(template: str) -> re.Pattern[str]:
    parts = _PLACEHOLDER.split(template)
    return re.compile("([^/]+)".join(re.escape(part) for part in parts))


def normalized(path: str) -> str:
    """The path as templates are matched against: no query, no empty segments."""
    return "/" + "/".join(_segments(path))


def matches(template: str, path: str) -> bool:
    return _compiled(template).fullmatch(normalized(path)) is not None


def parameters(template: str, path: str) -> list[tuple[str, str]]:
    """The value each placeholder has in a concrete path."""
    found = _compiled(template).fullmatch(normalized(path))
    names = [name[1:-1] for name in _PLACEHOLDER.findall(template)]
    return list(zip(names, found.groups(), strict=True)) if found else []


def specificity(template: str) -> tuple[int, int]:
    """Higher for the template to prefer when several match the same path."""
    return -len(_PLACEHOLDER.findall(template)), len(template)


def area_prefixes(
    endpoints: Iterable[Location], existing: Set[Location] = frozenset()
) -> dict[Location, str]:
    """The path prefix each endpoint is grouped under: "" for the host itself.

    The first segment that means something, when at least two endpoints share it:
    `/login` and `/about` alone do not make an area each. One of the `existing`
    (host and prefix) is enough for a single endpoint.
    """
    prefixes: dict[Location, str] = {}
    for host, template in set(endpoints):
        telling = (s for s in _segments(template) if not _GENERIC.fullmatch(s))
        first = next(telling, "")
        usable = len(first) <= 100 and not ("{" in first or _FILE.fullmatch(first))
        prefixes[host, template] = first if usable else ""
    shared = Counter((host, prefix) for (host, _), prefix in prefixes.items())
    return {
        (host, template): prefix
        if shared[host, prefix] > 1 or (host, prefix) in existing
        else ""
        for (host, template), prefix in prefixes.items()
    }
