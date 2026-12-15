"""Parameters seen in requests, with a few of their values."""

import json
from collections.abc import Iterable
from urllib.parse import parse_qsl, urlsplit

from app.http_message import head_text
from app.models import Parameter, ParameterPlace
from app.paths import parameters

_VALUES = 3
_VALUE_LENGTH = 80


def _text(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace("\x00", "�")
    return text if len(text) <= _VALUE_LENGTH else text[: _VALUE_LENGTH - 1] + "…"


def _body(request: bytes) -> list[tuple[str, object]]:
    """The fields of a form or of a JSON object, first level only."""
    body = request.partition(b"\r\n\r\n")[2]
    if not body:
        return []
    content_type = next(
        (
            line.partition(":")[2].lower()
            for line in head_text(request).splitlines()
            if line.lower().startswith("content-type:")
        ),
        "",
    )
    if "x-www-form-urlencoded" in content_type:
        pairs = parse_qsl(body.decode(errors="replace"), keep_blank_values=True)
        return [*pairs]
    if "json" in content_type:
        try:
            data = json.loads(body)
        except ValueError, RecursionError:
            return []
        if isinstance(data, list) and data:
            data = data[0]
        return [*data.items()] if isinstance(data, dict) else []
    return []


def sample_parameters(
    template: str, requests: Iterable[tuple[str, bytes]]
) -> list[Parameter]:
    """What path, query and body carry, from (path, raw request) pairs."""
    found: dict[tuple[ParameterPlace, str], Parameter] = {}

    def add(place: ParameterPlace, name: str, value: object) -> None:
        name = _text(name)
        parameter = found.setdefault(
            (place, name), Parameter(place=place, name=name, values=[])
        )
        text = _text(value)
        if len(parameter.values) < _VALUES and text not in parameter.values:
            parameter.values.append(text)

    for path, request in requests:
        for name, value in parameters(template, path):
            add(ParameterPlace.path, name, value)
        try:
            query = urlsplit(path).query
        except ValueError:
            query = path.partition("?")[2]
        for name, value in parse_qsl(query, keep_blank_values=True):
            add(ParameterPlace.query, name, value)
        for name, content in _body(request):
            add(ParameterPlace.body, name, content)
    order = list(ParameterPlace)
    return sorted(found.values(), key=lambda p: order.index(p.place))
