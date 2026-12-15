import socket
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, func, select

from app.burp import Burp, get_burp
from app.burp.extension import ExtensionClient
from app.burp.mcp import McpClient
from app.core.db import engine
from app.main import app
from app.models import ExchangeContent
from tests.fake_burp import FakeBurp, sample_traffic

REQUEST = "GET /item/{} HTTP/2\nHost: shop.example.com\n\n"
RESPONSE = "HTTP/2 200 OK\nContent-Type: application/json\n\n{{}}"


@pytest.fixture
def url(client: TestClient) -> str:
    project = client.post("/api/v1/projects/", json={"name": "acme"}).json()
    return f"/api/v1/projects/{project['id']}/exchanges/"


def sync(client: TestClient, url: str) -> dict[str, Any]:
    response = client.post(f"{url}sync")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def mcp_result(received: int, added: int, unreadable: int) -> dict[str, Any]:
    return {
        "source": "mcp",
        "received": received,
        "added": added,
        "completed": 0,
        "left_out": {"scope": 0, "host": 0, "asset": 0},
        "unreadable": unreadable,
    }


def test_status(burp: FakeBurp, client: TestClient) -> None:
    status = client.get("/api/v1/burp/status").json()
    assert status == {"state": "connected", "source": "mcp", "detail": None}
    assert burp.reads == []  # looking must not open a dialog in Burp


def test_status_unreachable(client: TestClient) -> None:
    status = client.get("/api/v1/burp/status").json()
    assert status["state"] == "unreachable"
    assert "HackBot Bridge" in status["detail"]


def test_status_wrong_server(burp: FakeBurp, client: TestClient) -> None:
    mcp = McpClient(burp.url.replace("/mcp", "/nope"))
    wrong = Burp(ExtensionClient("http://127.0.0.1:9"), mcp)
    app.dependency_overrides[get_burp] = lambda: wrong
    status = client.get("/api/v1/burp/status").json()
    assert status["state"] == "error"
    assert client.get("/api/v1/projects/").status_code == 200


def test_burp_sees_a_local_host_name(
    burp: FakeBurp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Burp refuses any Host that is not local; a container uses another name."""
    resolve = socket.getaddrinfo

    def fake_dns(host: Any, *args: Any, **kwargs: Any) -> Any:
        name = host.decode() if isinstance(host, bytes) else host
        known = "127.0.0.1" if name == "host.docker.internal" else host
        return resolve(known, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)
    McpClient(f"http://host.docker.internal:{burp.port}/mcp").check()


def test_sync_stores_raw_messages(burp: FakeBurp, client: TestClient, url: str) -> None:
    sample_traffic(burp)
    assert sync(client, url) == mcp_result(7, 7, 0)

    listed = client.get(url).json()
    assert listed["count"] == 7
    assert [e["path"] for e in listed["data"]][::-1][:2] == ["/", "/api/v1/auth/login"]
    login = listed["data"][-2]
    assert login["method"] == "POST"
    assert login["host"] == "shop.example.com"
    assert login["status"] == 200
    assert login["media_type"] == "application/json"
    assert login["comment"] == "user_id is numeric: look for IDOR"
    assert "request" not in login

    detail = client.get(f"{url}{login['id']}").json()
    assert detail["request"] == burp.items[1]["request"]
    assert detail["response"] == burp.items[1]["response"]


def test_cut_and_missing_responses_are_marked(
    burp: FakeBurp, client: TestClient, url: str
) -> None:
    sample_traffic(burp)
    sync(client, url)
    by_path = {e["path"]: e for e in client.get(url).json()["data"]}
    users = by_path["/api/v1/users?page=1&per_page=200"]
    assert users["response_truncated"] is True
    assert users["request_truncated"] is False
    assert by_path["/"]["response_truncated"] is False

    export = client.get(f"{url}{by_path['/api/v1/export']['id']}").json()
    assert export["status"] is None
    assert export["response"] is None


def test_syncing_again_adds_only_what_is_new(
    burp: FakeBurp, client: TestClient, url: str
) -> None:
    for n in (1, 2, 1):  # the same request twice is two captures
        burp.capture(REQUEST.format(n), RESPONSE)
    assert sync(client, url)["added"] == 3
    assert sync(client, url) == mcp_result(3, 0, 0)
    burp.capture(REQUEST.format(1), RESPONSE)
    assert sync(client, url)["added"] == 1

    # Burp restarted with an empty history: what was imported stays.
    burp.items.clear()
    assert sync(client, url) == mcp_result(0, 0, 0)
    listed = client.get(url).json()
    assert listed["count"] == 2
    assert [e["hits"] for e in listed["data"]] == [3, 1]


def test_long_history_is_read_in_pages(
    burp: FakeBurp, client: TestClient, url: str
) -> None:
    for n in range(1001):
        burp.capture(REQUEST.format(n), RESPONSE)
    assert sync(client, url)["added"] == 1001
    assert burp.reads == [(1000, 0), (1000, 1000)]

    first = client.get(url, params={"limit": 2}).json()
    assert first["count"] == 1001
    assert [e["path"] for e in first["data"]] == ["/item/1000", "/item/999"]
    last = client.get(url, params={"limit": 2, "offset": 1000}).json()
    assert [e["path"] for e in last["data"]] == ["/item/0"]


def test_awkward_content_survives(burp: FakeBurp, client: TestClient, url: str) -> None:
    body = 'NUL \x00, emoji 🚇, "quotes", \\n literal\n\nblank lines\n\n{}'
    burp.capture(f"POST /\x00 HTTP/1.1\nHost: a.test\n\n{body}", RESPONSE)
    sync(client, url)
    exchange = client.get(url).json()["data"][0]
    detail = client.get(f"{url}{exchange['id']}").json()
    assert detail["request"] == burp.items[0]["request"]


def test_unreadable_items_are_counted(
    burp: FakeBurp, client: TestClient, url: str
) -> None:
    burp.capture(REQUEST.format(1), RESPONSE)
    burp.items.append({"unexpected": True})
    assert sync(client, url) == mcp_result(2, 1, 1)


def test_denied_in_burp(burp: FakeBurp, client: TestClient, url: str) -> None:
    sample_traffic(burp)
    burp.denied = True
    response = client.post(f"{url}sync")
    assert response.status_code == 403
    assert "denied in Burp" in response.json()["detail"]
    assert client.get(url).json()["count"] == 0
    assert len(burp.reads) == 1  # a denial is never retried


def test_sync_without_burp(client: TestClient, url: str) -> None:
    response = client.post(f"{url}sync")
    assert response.status_code == 503
    assert "not reachable" in response.json()["detail"]


def test_exchanges_belong_to_their_project(
    burp: FakeBurp, client: TestClient, url: str
) -> None:
    burp.capture(REQUEST.format(1), RESPONSE)
    sync(client, url)
    exchange = client.get(url).json()["data"][0]
    other = client.post("/api/v1/projects/", json={"name": "other"}).json()
    others = f"/api/v1/projects/{other['id']}/exchanges/"
    assert client.get(others).json()["count"] == 0
    assert client.get(f"{others}{exchange['id']}").status_code == 404
    assert client.get(f"{url}{uuid.uuid4()}").status_code == 404

    client.delete(url.removesuffix("exchanges/").rstrip("/"))
    with Session(engine) as session:
        left = session.exec(select(func.count()).select_from(ExchangeContent)).one()
    assert left == 0
