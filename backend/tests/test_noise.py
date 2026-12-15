import pytest

from app import noise
from app.exclusion import Filter
from app.http_message import split_media
from app.ingest import _dedup_key
from app.models import Classification, ScopeRuleInput

HEAD = b"HTTP/2 200 OK\r\n\r\n"


def key(
    method: str = "POST", host: str = "h.test", path: str = "/a", body: bytes = b"x=1"
) -> bytes:
    request = b"%s %s HTTP/2\r\nDate: now\r\n\r\n" % (method.encode(), path.encode())
    return _dedup_key(method, host, path, request + body)


def test_dedup_key() -> None:
    assert key() == key()
    others = {key(method="PUT"), key(host="i.test"), key(path="/a?b=1"), key(body=b"")}
    assert len(others | {key()}) == 5
    request = b"POST /a HTTP/1.1\r\nCookie: other\r\n\r\nx=1"
    assert _dedup_key("POST", "h.test", "/a", request) == key()


@pytest.mark.parametrize(
    ("method", "host", "path", "is_data", "reason"),
    [
        ("GET", "shop.test", "/app.CSS?v=3", False, "asset"),
        ("GET", "shop.test", "/users/1", False, None),
        ("GET", "shop.test", "/css", False, None),
        ("GET", "shop.test", "/app.js", False, None),
        ("GET", "shop.test", "/account/x.css", True, None),
        ("POST", "shop.test", "/upload.png", False, None),
        ("GET", "ads.test", "/", True, "host"),
        ("GET", "eu.ads.test:8443", "/", True, "host"),
        ("GET", "bads.test", "/", True, None),
        ("GET", "", "/", False, None),
        ("GET", "[broken", "/", False, None),
    ],
)
def test_noise(
    method: str, host: str, path: str, is_data: bool, reason: str | None
) -> None:
    rules = Filter(frozenset({"css", "png"}), frozenset({"ads.test"}), scope=None)
    found = rules.exclude(method, host, path, secure=True, is_data=is_data)
    assert found == reason


def test_scope_comes_first_and_needs_a_confirmation() -> None:
    inside = ScopeRuleInput(
        pattern="*.shop.test", classification=Classification.in_scope
    )
    rules = Filter(frozenset({"css"}), frozenset({"ads.test"}), scope=[inside])

    def exclude(host: str, path: str) -> str | None:
        return rules.exclude("GET", host, path, secure=True, is_data=False)

    assert exclude("ads.test", "/") == "scope"
    assert exclude("api.shop.test", "/") is None
    assert exclude("api.shop.test", "/a.css") == "asset"


@pytest.mark.parametrize(
    ("pattern", "host", "reason"),
    [
        ("*.ads.test", "eu.ads.test", None),
        ("api.ads.test", "api.ads.test", None),
        ("api.ads.test:8443", "api.ads.test:8443", None),
        ("*.shop.test", "cdn.shop.test", "host"),
        ("cdn.shop.test", "cdn.shop.test", None),
    ],
)
def test_a_target_is_not_noise(pattern: str, host: str, reason: str | None) -> None:
    inside = ScopeRuleInput(pattern=pattern, classification=Classification.in_scope)
    hosts = frozenset({"ads.test", "cdn.shop.test"})
    rules = Filter(frozenset({"css"}), hosts, scope=[inside])
    assert rules.exclude("GET", host, "/", secure=True, is_data=False) == reason
    asset = rules.exclude("GET", host, "/a.css", secure=True, is_data=False)
    assert asset == (reason or "asset")


def test_entries_are_normalized() -> None:
    assert noise.parse_extension(" *.PNG ") == "png"
    assert noise.parse_host("*.CDN.example.com.") == "cdn.example.com"
    for wrong in ("", "a b", "tar.gz"):
        with pytest.raises(noise.InvalidEntry):
            noise.parse_extension(wrong)
    for wrong in ("", "com", "https://a.test", "a.test/b", "a..test"):
        with pytest.raises(noise.InvalidEntry):
            noise.parse_host(wrong)
    assert [noise.parse_extension(e) for e in noise.EXTENSIONS] == [*noise.EXTENSIONS]
    assert [noise.parse_host(h) for h in noise.HOSTS] == [*noise.HOSTS]


@pytest.mark.parametrize(
    ("media_type", "body", "dropped"),
    [
        ("image/png", b"\x89PNG\x00", True),
        ("font/woff2", b"wOF2\x00", True),
        ("application/font-woff", b"wOFF\x00", True),
        ("video/mp4", b"\x00\x00", True),
        ("image/png", b"", False),
        ("image/png", b"<script>\x00", False),
        ("image/png", b"just text", False),
        ("image/svg+xml", b"<svg/>\x00", False),
        ("application/pdf", b"%PDF\x00", False),
        ("application/json", b"{\x00}", False),
    ],
)
def test_media_bodies(media_type: str, body: bytes, dropped: bool) -> None:
    expected = (HEAD, len(body)) if dropped else (HEAD + body, None)
    assert split_media(HEAD + body, media_type) == expected
