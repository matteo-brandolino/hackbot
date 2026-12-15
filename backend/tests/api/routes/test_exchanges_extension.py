from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.routes.test_exchanges import sync, url
from tests.fake_burp import FakeBurp, sample_traffic
from tests.fake_extension import FakeExtension

__all__ = ["url"]  # the fixture

HEAD = b"HTTP/2 200 OK\r\nContent-Type: application/json\r\n\r\n"


def get(path: str, host: str = "shop.example.com") -> bytes:
    return f"GET {path} HTTP/2\r\nHost: {host}\r\n\r\n".encode()


def outcome(result: dict[str, Any]) -> tuple[int, int, int]:
    assert result["source"] == "extension"
    return result["received"], result["added"], result["completed"]


def detail(client: TestClient, url: str, position: int) -> dict[str, Any]:
    data = client.get(url).json()["data"]
    exchange = next(e for e in data if e["position"] == position)
    found: dict[str, Any] = client.get(f"{url}{exchange['id']}").json()
    return found


def test_extension_is_preferred(extension: FakeExtension, client: TestClient) -> None:
    status = client.get("/api/v1/burp/status").json()
    assert status == {"state": "connected", "source": "extension", "detail": None}
    extension.denied = True  # looking needs no approval
    assert client.get("/api/v1/burp/status").json()["state"] == "connected"


@pytest.mark.parametrize("status", [{"name": "something else"}, [], "?"])
def test_another_program_on_the_port_is_ignored(
    extension: FakeExtension, client: TestClient, status: Any
) -> None:
    extension.status = status
    assert client.get("/api/v1/burp/status").json()["source"] == "mcp"


def test_version_mismatch_is_explained(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.status = {"name": "hackbot-bridge", "api": 1}
    status = client.get("/api/v1/burp/status").json()
    assert status["state"] == "error"
    assert "different version" in status["detail"]
    assert client.post(f"{url}sync").status_code == 502


def test_messages_are_whole(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    body = b'{"users": "' + b"x" * 300_000 + b'"}'
    extension.capture(get("/users"), HEAD + body, comment="look")
    extension.capture(
        get("/admin", "admin.example.com:8443"),
        None,
        host="admin.example.com",
        port=8443,
    )
    assert outcome(sync(client, url)) == (2, 2, 0)

    users = detail(client, url, 0)
    assert users["response"] == (HEAD + body).decode()
    assert users["response_truncated"] is False
    assert users["secure"] is True
    assert users["captured_at"] == "2025-12-14T08:13:20.124000Z"
    assert users["comment"] == "look"
    assert users["host"] == "shop.example.com"
    assert detail(client, url, 1)["host"] == "admin.example.com:8443"


def test_only_what_is_missing_is_transferred(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/a"), HEAD)
    waiting = extension.capture(get("/slow"), None)
    sync(client, url)
    extension.asked.clear()
    assert outcome(sync(client, url)) == (2, 0, 0)
    assert extension.asked == []

    waiting.response = HEAD + b"{}"
    extension.capture(get("/a"), HEAD)  # same request, another capture
    assert outcome(sync(client, url)) == (3, 1, 1)
    assert extension.asked == [2, 3]
    assert detail(client, url, 1)["status"] == 200
    assert client.get(url).json()["count"] == 2
    assert detail(client, url, 2)["hits"] == 2


def test_another_burp_project_reuses_the_ids(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    extension.capture(get("/old"), HEAD)
    sync(client, url)
    extension.items.clear()
    extension.capture(get("/new"), HEAD).time += 60_000
    assert outcome(sync(client, url)) == (1, 1, 0)
    assert client.get(url).json()["count"] == 2


def test_a_long_history_takes_several_batches(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    for n in range(1100):
        extension.capture(get(f"/item/{n}"), HEAD)
    assert outcome(sync(client, url)) == (1100, 1100, 0)
    newest = client.get(url, params={"limit": 1}).json()["data"][0]
    assert newest["path"] == "/item/1099"


def test_an_interrupted_sync_goes_on_from_there(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    for n in range(5):
        extension.capture(get(f"/item/{n}"), HEAD)
    extension.break_after = 3
    response = client.post(f"{url}sync")
    assert response.status_code == 502
    assert "sync again" in response.json()["detail"]
    assert client.get(url).json()["count"] == 3

    extension.break_after = None
    extension.asked.clear()
    assert outcome(sync(client, url)) == (5, 2, 0)
    assert extension.asked == [4, 5]


def test_denial_does_not_fall_back(
    burp: FakeBurp, extension: FakeExtension, client: TestClient, url: str
) -> None:
    sample_traffic(burp)
    extension.denied = True
    assert client.post(f"{url}sync").status_code == 403
    assert burp.reads == []


def mirror(burp: FakeBurp, extension: FakeExtension) -> None:
    """The traffic of the MCP server, as our extension would see it."""
    for item in burp.items[len(extension.items) :]:
        missing = item["response"] == "<no response>"
        extension.capture(
            item["request"].encode(),
            None if missing else item["response"].encode(),
            comment=item["notes"],
        )


def without_extension(extension: FakeExtension, client: TestClient, url: str) -> Any:
    ours, extension.status = extension.status, None
    try:
        return sync(client, url)
    finally:
        extension.status = ours


def test_cut_exchanges_are_completed_not_duplicated(
    burp: FakeBurp, extension: FakeExtension, client: TestClient, url: str
) -> None:
    sample_traffic(burp)
    burp.capture(
        "GET /città HTTP/2\nHost: shop.example.com\n\n",
        "HTTP/2 200 OK\n\n" + "perché 🚇 " * 900,
    )
    assert without_extension(extension, client, url)["added"] == 8
    before = [e["id"] for e in client.get(url).json()["data"]]
    assert detail(client, url, 2)["response_truncated"] is True

    burp.items[6]["response"] = HEAD.decode() + "{}"  # arrived in the meantime
    mirror(burp, extension)
    assert outcome(sync(client, url)) == (8, 0, 8)
    assert [e["id"] for e in client.get(url).json()["data"]] == before
    for position in (2, 6, 7):
        whole = detail(client, url, position)
        assert whole["response"] == burp.items[position]["response"]
        assert whole["response_truncated"] is False


def test_repeated_requests_stay_separate_when_completed(
    burp: FakeBurp, extension: FakeExtension, client: TestClient, url: str
) -> None:
    for tail in ("a", "b", "a"):
        burp.capture(
            "GET /poll HTTP/2\nHost: h.test\n\n", HEAD.decode() + "z" * 6000 + tail
        )
    without_extension(extension, client, url)
    mirror(burp, extension)
    assert outcome(sync(client, url)) == (3, 0, 3)
    listed = client.get(url).json()["data"]
    assert [e["hits"] for e in listed] == [3]
    captures = client.get(url + listed[0]["id"]).json()["captures"]
    bodies = [client.get(url + c["id"]).json()["response"][-1] for c in captures]
    assert bodies == ["a", "b", "a"]


def test_the_mcp_server_does_not_bring_back_cut_copies(
    burp: FakeBurp, extension: FakeExtension, client: TestClient, url: str
) -> None:
    sample_traffic(burp)
    mirror(burp, extension)
    sync(client, url)
    assert without_extension(extension, client, url)["added"] == 0

    burp.capture("GET /later HTTP/2\nHost: shop.example.com\n\n", HEAD.decode())
    assert without_extension(extension, client, url)["added"] == 1
    mirror(burp, extension)
    assert outcome(sync(client, url)) == (8, 0, 1)
    assert client.get(url).json()["count"] == 8


def test_bodies_that_are_not_text(
    extension: FakeExtension, client: TestClient, url: str
) -> None:
    png = b"\x89PNG\r\n\x1a\n\x00\x01\xff"
    head = b"HTTP/2 200 OK\r\nContent-Type: image/png\r\n\r\n"
    extension.capture(get("/logo"), head + png)
    latin = b"HTTP/2 200 OK\r\nContent-Type: text/html; charset=iso-8859-1\r\n\r\n"
    extension.capture(get("/it"), latin + "perché".encode("latin-1"))
    undeclared = b"HTTP/2 200 OK\r\n\r\n" + "perché".encode("latin-1")
    extension.capture(get("/it2"), undeclared)
    sync(client, url)

    logo = detail(client, url, 0)
    assert logo["response"] == head.decode()
    assert logo["response_binary_size"] is None
    assert logo["response_omitted_size"] == len(png)
    assert logo["response_truncated"] is False
    assert logo["request_binary_size"] is None
    assert detail(client, url, 1)["response"].endswith("perché")
    assert detail(client, url, 2)["response"].endswith("perché")
