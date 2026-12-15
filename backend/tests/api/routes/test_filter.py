from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.routes.test_exchanges import sync, url
from tests.api.routes.test_exchanges_extension import HEAD, get, without_extension
from tests.fake_burp import FakeBurp
from tests.fake_extension import FakeExtension

__all__ = ["url"]  # the fixture

PNG = b"HTTP/2 200 OK\r\nContent-Type: image/png\r\n\r\n\x89PNG\x00"


def paths(client: TestClient, url: str, **query: Any) -> list[str]:
    return [e["path"] for e in client.get(url, params=query).json()["data"]]


def scope(client: TestClient, url: str, *patterns: str) -> None:
    rules = [{"pattern": p, "classification": "in_scope"} for p in patterns]
    body = {"program_rules": "", "rules": rules}
    where = url.replace("/exchanges/", "/scope/")
    assert client.put(where, json=body).status_code == 200


def save(client: TestClient, url: str, extensions: list[str], hosts: list[str]) -> Any:
    body = {"extensions": extensions, "hosts": hosts}
    return client.put(url.replace("/exchanges/", "/filter/"), json=body)


def test_noise_stays_in_burp(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/logo.png"), PNG)
    extension.capture(get("/collect"), HEAD, host="www.google-analytics.com")
    extension.capture(get("/account/x.css"), HEAD)  # data behind a static name
    result = sync(client, url)
    assert (result["received"], result["added"]) == (3, 1)
    assert result["left_out"] == {"scope": 0, "host": 1, "asset": 1}
    assert extension.asked == [3]
    assert paths(client, url) == ["/account/x.css"]


def test_out_of_scope_stays_in_burp_until_the_scope_is_widened(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/a"), HEAD)
    extension.capture(get("/private"), HEAD, host="mail.test")
    scope(client, url, "shop.example.com")
    result = sync(client, url)
    assert result["left_out"]["scope"] == 1
    assert extension.asked == [1]

    scope(client, url, "shop.example.com", "mail.test")
    assert sync(client, url)["added"] == 1
    assert paths(client, url) == ["/private", "/a"]


def test_without_a_scope_nothing_is_out_of_it(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/"), HEAD, host="anything.test")
    assert sync(client, url)["added"] == 1


def test_stored_traffic_is_hidden_and_shown_again(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/a"), HEAD)
    extension.capture(get("/b"), HEAD, host="cdn.test")
    sync(client, url)
    scope(client, url, "shop.example.com")
    assert paths(client, url) == ["/a"]
    assert paths(client, url, hidden=True) == ["/b"]
    listed = client.get(url).json()
    assert (listed["count"], listed["hidden"]) == (1, 1)
    hidden = client.get(url, params={"hidden": True}).json()["data"][0]
    assert client.get(url + hidden["id"]).json()["excluded_by"] == "scope"
    assert sync(client, url)["added"] == 0

    client.delete(url.replace("/exchanges/", "/scope/"))
    assert paths(client, url) == ["/b", "/a"]


def test_filter_is_editable(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    where = url.replace("/exchanges/", "/filter/")
    before = client.get(where).json()
    assert before["extensions"] == before["default_extensions"]
    assert before["hosts"] == before["default_hosts"]

    extension.capture(get("/logo.png"), PNG)
    extension.capture(get("/a"), HEAD, host="eu.cdn.test")
    sync(client, url)
    saved = save(client, url, [".JS", "js"], ["*.CDN.test"]).json()
    assert (saved["extensions"], saved["hosts"]) == (["js"], ["cdn.test"])
    assert saved["hidden"] == 1
    assert sync(client, url)["added"] == 1  # png is welcome now
    assert paths(client, url) == ["/logo.png"]


@pytest.mark.parametrize(
    ("extensions", "hosts", "wrong"),
    [(["a b"], [], "a b"), ([], ["https://a.test/"], "https://a.test/")],
)
def test_wrong_entries_change_nothing(
    client: TestClient, url: str, extensions: list[str], hosts: list[str], wrong: str
) -> None:
    response = save(client, url, extensions, hosts)
    assert response.status_code == 422
    assert wrong in response.json()["detail"]
    saved = client.get(url.replace("/exchanges/", "/filter/")).json()
    assert saved["hosts"] == saved["default_hosts"]


def test_repeated_requests_are_listed_once(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/poll"), HEAD + b"1")
    extension.capture(get("/other"), HEAD)
    extension.capture(get("/poll"), b"HTTP/2 401 Unauthorized\r\n\r\n")
    assert sync(client, url)["added"] == 3
    listed = client.get(url).json()
    assert listed["count"] == 2
    assert [(e["path"], e["hits"]) for e in listed["data"]] == [
        ("/poll", 2),
        ("/other", 1),
    ]
    latest = client.get(url + listed["data"][0]["id"]).json()
    assert [c["status"] for c in latest["captures"]] == [401, 200]
    older = client.get(url + latest["captures"][1]["id"]).json()
    assert older["response"].endswith("1")
    assert older["hits"] == 2


def test_pages_count_requests_not_captures(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    for path in ("/a", "/b", "/a", "/c"):
        extension.capture(get(path), HEAD)
    sync(client, url)
    assert paths(client, url, limit=2) == ["/c", "/a"]
    assert paths(client, url, limit=2, offset=2) == ["/b"]


def test_mcp_traffic_is_filtered_after_arriving(
    burp: FakeBurp, client: TestClient, url: str
) -> None:
    burp.capture("GET /a HTTP/2\nHost: shop.example.com\n\n", HEAD.decode())
    burp.capture("GET /b HTTP/2\nHost: other.test\n\n", HEAD.decode())
    burp.capture("GET /c.woff2 HTTP/2\nHost: shop.example.com\n\n", "HTTP/2 200 OK\n\n")
    scope(client, url, "shop.example.com")
    result = sync(client, url)
    assert (result["source"], result["added"]) == ("mcp", 1)
    assert result["left_out"] == {"scope": 1, "host": 0, "asset": 1}


def test_mcp_recognizes_media_stored_without_body(
    burp: FakeBurp, extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/avatar"), PNG)
    sync(client, url)
    burp.capture(
        "GET /avatar HTTP/2\nHost: shop.example.com\n\n",
        PNG.decode("latin-1").replace("\r\n", "\n"),
    )
    assert without_extension(extension, client, url)["added"] == 0
