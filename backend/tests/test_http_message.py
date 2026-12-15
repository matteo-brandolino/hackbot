import pytest

from app.http_message import (
    RequestSummary,
    readable,
    summarize_request,
    summarize_response,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "GET /a?b=1 HTTP/2\r\nHost: Shop.Example.com\r\n\r\nHost: body.test",
            ("GET", "shop.example.com", "/a?b=1"),
        ),
        (
            "POST http://example.com:8080/x?y HTTP/1.1\r\n\r\n",
            ("POST", "example.com:8080", "/x?y"),
        ),
        ("GET /odd path HTTP/1.1\nhost: a.test", ("GET", "a.test", "/odd path")),
        ("GET /cut... (truncated)", ("GET", "", "/cut...")),
        ("GET http://[bad HTTP/1.1\r\n\r\n", ("GET", "", "http://[bad")),
        ("", ("", "", "")),
    ],
)
def test_summarize_request(raw: str, expected: tuple[str, str, str]) -> None:
    assert summarize_request(raw) == RequestSummary(*expected)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "HTTP/2 200 OK\r\nContent-Type: Text/HTML; charset=utf-8\r\n\r\n",
            (200, "text/html"),
        ),
        ("HTTP/1.1 204\r\n\r\n", (204, "")),
        ("not http", (None, "")),
        ("", (None, "")),
    ],
)
def test_summarize_response(raw: str, expected: tuple[int | None, str]) -> None:
    assert summarize_response(raw) == expected


def test_readable_message_cut_inside_a_character() -> None:
    cut = b"HTTP/2 200 OK\r\n\r\n" + "caffè perché".encode()[:-1]
    assert readable(cut, cut=True) == ("HTTP/2 200 OK\r\n\r\ncaffè perch", None)
