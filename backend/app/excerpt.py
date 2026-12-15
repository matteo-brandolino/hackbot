"""Fit an HTTP message in a prompt, and say what was left out.

Plain code, no AI. What fits is kept as it is; otherwise the body is reduced by
kind: JSON keeps its shape and the first items of long lists, HTML keeps forms,
links, scripts, comments and text, anything else its beginning and end.
"""

import json
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

from app.http_message import summarize_response

# Long header values are mostly tokens: the start tells what they are.
_HEADER = 600
_HTML = 2_000_000
# Items of a list and characters of a text, less and less until it fits.
_JSON_STEPS = ((50, 2000), (20, 500), (10, 200), (5, 100), (3, 60), (1, 40))


@dataclass
class Excerpt:
    text: str
    # What is missing, in words. Empty when the message is whole.
    left_out: list[str] = field(default_factory=list)


def _size(text: str) -> int:
    return len(text.encode(errors="replace"))


def _ends(text: str, limit: int) -> tuple[str, int]:
    """Beginning and end, within `limit` bytes, and how many were left out."""
    data = text.encode(errors="replace")
    if len(data) <= limit:
        return text, 0
    room = max(limit - 60, 0)
    head, tail = room - room // 3, room // 3
    lost = len(data) - head - tail
    start = data[:head].decode(errors="ignore")
    end = data[len(data) - tail :].decode(errors="ignore")
    return f"{start}\n[… {lost:,} bytes left out …]\n{end}", lost


def _shorten(value: Any, items: int, length: int, lost: Counter[str]) -> Any:
    if isinstance(value, str) and len(value) > length:
        more = len(value) - length
        lost["characters of long texts"] += more
        return f"{value[:length]}[… {more:,} more characters]"
    if isinstance(value, list):
        kept = [_shorten(v, items, length, lost) for v in value[:items]]
        if more := len(value) - len(kept):
            lost["list items"] += more
            kept.append(f"[… {more:,} more items]")
        return kept
    if isinstance(value, dict):
        # Fields tell the shape: they are dropped later than items.
        names = list(value)[: items * 10]
        fields = {k: _shorten(value[k], items, length, lost) for k in names}
        if more := len(value) - len(names):
            lost["object fields"] += more
            fields["…"] = f"[… {more:,} more fields]"
        return fields
    return value


def _json(body: str, limit: int) -> Excerpt | None:
    try:
        data = json.loads(body)
        text, lost = "", Counter[str]()
        for items, length in _JSON_STEPS:
            lost = Counter()
            short = _shorten(data, items, length, lost)
            text = json.dumps(short, ensure_ascii=False)
            if _size(text) <= limit:
                break
    except ValueError, RecursionError:
        return None
    left_out = [f"{count:,} {what}" for what, count in lost.items()]
    text, cut = _ends(text, limit)
    if cut:
        left_out.append(f"{cut:,} bytes in the middle")
    return Excerpt(text, left_out)


class _Page(HTMLParser):
    _FORM = frozenset(
        ("form", "input", "select", "option", "textarea", "button", "iframe")
    )

    def __init__(self) -> None:
        super().__init__()
        self.parts: dict[str, list[str]] = {
            name: [] for name in ("Forms", "Links", "Comments", "Scripts", "Text")
        }
        self._inside = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._inside = tag if tag in ("script", "style") else ""
        shown = "".join(
            f' {name}="{value}"' if value is not None else f" {name}"
            for name, value in attrs
            if name not in ("class", "style")
        )
        if tag in self._FORM:
            self.parts["Forms"].append(f"<{tag}{shown}>")
        elif tag == "script" and shown:
            self.parts["Scripts"].append(f"<script{shown}>")
        elif tag in ("a", "area", "base"):
            if href := dict(attrs).get("href"):
                self.parts["Links"].append(href)

    def handle_endtag(self, tag: str) -> None:
        self._inside = ""
        if tag == "form":
            self.parts["Forms"].append("</form>")

    def handle_comment(self, data: str) -> None:
        self.parts["Comments"].append(data.strip())

    def handle_data(self, data: str) -> None:
        if text := data.strip():
            if self._inside == "script":
                self.parts["Scripts"].append(text)
            elif not self._inside:
                self.parts["Text"].append(" ".join(text.split()))


def _html(body: str, limit: int) -> Excerpt:
    page = _Page()
    page.feed(body[:_HTML])
    page.close()
    sections = {
        name: "\n".join(dict.fromkeys(lines) if name == "Links" else lines)
        for name, lines in page.parts.items()
        if lines
    }
    left_out = ["the layout of the page"]
    if len(body) > _HTML:
        left_out.append(f"everything after the first {_HTML:,} characters")
    # The short ones whole, the long ones share what remains.
    room = limit - sum(len(name) + 4 for name in sections)
    waiting = sorted(sections, key=lambda name: _size(sections[name]))
    for index, name in enumerate(waiting):
        share = max(room, 0) // (len(waiting) - index)
        sections[name], cut = _ends(sections[name], share)
        room -= _size(sections[name])
        if cut:
            left_out.append(f"{cut:,} bytes of its {name.lower()}")
    text = "\n\n".join(f"{name}:\n{part}" for name, part in sections.items())
    return Excerpt(text, left_out)


def _reduce_body(body: str, media_type: str, limit: int) -> Excerpt:
    if _size(body) <= limit:
        return Excerpt(body)
    start = body[:200].lstrip().lower()
    if "json" in media_type or start[:1] in ("{", "["):
        if short := _json(body, limit):
            return short
    if "html" in media_type or start.startswith(("<!doctype html", "<html")):
        return _html(body, limit)
    text, cut = _ends(body, limit)
    return Excerpt(text, [f"{cut:,} bytes in the middle"])


def reduce_message(raw: str, limit: int) -> Excerpt:
    """A request or response in about `limit` bytes."""
    head, _, body = raw.replace("\r\n", "\n").partition("\n\n")
    left_out = []
    lines = []
    shortened = 0
    for line in head.split("\n"):
        if len(line) > _HEADER:
            shortened += 1
            line = f"{line[:_HEADER]}[… {len(line) - _HEADER:,} more characters]"
        lines.append(line)
    if shortened:
        left_out.append(f"the end of {shortened} long header lines")
    # However many headers there are, the body gets its half.
    head, cut = _ends("\n".join(lines), limit // 2)
    if cut:
        left_out.append(f"{cut:,} bytes of headers")
    if not body:
        return Excerpt(head, left_out)
    _, media_type = summarize_response(raw)
    short = _reduce_body(body, media_type, limit - _size(head))
    left_out += [f"{what} (body)" for what in short.left_out]
    return Excerpt(f"{head}\n\n{short.text}", left_out)
