import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.routes.test_app_map import Map, app_map
from tests.api.routes.test_exchanges import url
from tests.api.routes.test_exchanges_extension import HEAD, get
from tests.api.routes.test_filter import scope
from tests.conftest import FakeLLM

__all__ = ["app_map", "url"]  # the fixtures


def answer(**areas: list[int]) -> str:
    listed = [{"name": name, "endpoints": numbers} for name, numbers in areas.items()]
    return json.dumps({"areas": listed})


def where(app_map: Map) -> str:
    return app_map.url.replace("/map/", "/suggestions/")


def ask(app_map: Map) -> dict[str, list[str]]:
    response = app_map.client.post(where(app_map))
    assert response.status_code == 200, response.text
    return shape(response.json())


def shape(data: Any) -> dict[str, list[str]]:
    return {a["name"]: [e["path"] for e in a["endpoints"]] for a in data["areas"]}


def accept(app_map: Map, name: str, *paths: str) -> dict[str, list[str]]:
    ids = [app_map.endpoint(path)["id"] for path in paths]
    body = {"accept": [{"name": name, "endpoint_ids": ids}]}
    response = app_map.client.post(f"{where(app_map)}review", json=body)
    assert response.status_code == 200, response.text
    return shape(response.json())


def test_proposals_do_not_touch_the_map(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/about", "/login", "/user/1", "/user/list")
    before = app_map.areas()
    llm.content = answer(Authentication=[2], Profile=[3, 4])
    expected = {"Authentication": ["/login"], "Profile": ["/user/list", "/user/{id}"]}
    assert ask(app_map) == expected
    assert app_map.areas() == before
    assert shape(app_map.client.get(where(app_map)).json()) == expected


def test_what_the_ai_gets(app_map: Map, llm: FakeLLM) -> None:
    request = (
        b"POST /login?next=secret1 HTTP/2\r\nHost: shop.example.com\r\n"
        b"Cookie: sid=secret2\r\nContent-Type: application/json\r\n\r\n"
        b'{"password": "secret3"}'
    )
    app_map.burp.capture(request, HEAD + b'{"token": "secret4"}')
    script = b"HTTP/2 200 OK\r\nContent-Type: text/javascript\r\n\r\nx"
    app_map.burp.capture(get("/app.js"), script)
    app_map.browse()
    rules = {
        "program_rules": "No scanners.",
        "rules": [{"pattern": "*.example.com", "classification": "in_scope"}],
    }
    app_map.client.put(app_map.url.replace("/map/", "/scope/"), json=rules)
    llm.content = answer()
    ask(app_map)
    system, user = (m["content"] for m in llm.requests[-1]["messages"])
    assert "POST shop.example.com/login (next, password)" in user
    assert "secret" not in system + user
    assert "app.js" not in user
    assert "No scanners." in system


def test_accepting(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/about", "/login", "/user/1", "/user/list")
    llm.content = answer(Authentication=[2], Profile=[3, 4])
    ask(app_map)
    left = accept(app_map, "People", "/user/{id}", "/user/list")
    assert left == {"Authentication": ["/login"]}
    assert accept(app_map, "Auth", "/login") == {}
    app_map.browse("/user/new")  # the automatic area took the name, and goes on
    assert app_map.areas() == {
        "shop.example.com": ["/about"],
        "People": ["/user/list", "/user/new", "/user/{id}"],
        "Auth": ["/login"],
    }


def test_accepting_into_an_area_that_exists(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/about", "/login")
    app_map.client.post(f"{app_map.url}areas", json={"name": "Auth"})
    llm.content = answer(auth=[2])
    assert ask(app_map) == {"Auth": ["/login"]}
    assert "- Auth\n" in llm.requests[-1]["messages"][1]["content"]
    data = app_map.client.get(where(app_map)).json()
    assert data["areas"][0]["existing"] is True
    accept(app_map, "AUTH", "/login")
    assert app_map.areas() == {"shop.example.com": ["/about"], "Auth": ["/login"]}


def test_dismissing_and_moving_by_hand(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/about", "/login")
    before = app_map.areas()
    llm.content = answer(Pages=[1], Auth=[2])
    ask(app_map)
    body = {"dismiss": [app_map.endpoint("/about")["id"]]}
    left = app_map.client.post(f"{where(app_map)}review", json=body).json()
    assert shape(left) == {"Auth": ["/login"]}
    app_map.patch("/login", area_id=app_map.area_id("shop.example.com"))
    assert shape(app_map.client.get(where(app_map)).json()) == {}
    assert app_map.areas() == before


def test_what_was_decided_is_not_asked_again(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/about", "/login", "/user/1", "/user/x")
    app_map.client.put(
        f"{app_map.url}areas/{app_map.area_id('/user')}", json={"name": "People"}
    )
    app_map.patch("/login", area_id=app_map.area_id("People"))
    llm.content = answer()
    ask(app_map)
    user = llm.requests[-1]["messages"][1]["content"]
    assert user.count("shop.example.com") == 1
    assert "/about" in user
    scope(app_map.client, app_map.exchanges, "other.test")
    response = app_map.client.post(where(app_map))
    assert response.status_code == 409


def test_a_confused_answer_is_cleaned(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/a", "/b", "/c")
    llm.content = json.dumps(
        {
            "areas": [
                {"name": " Two\nlines ", "endpoints": [1, 99, 0, -1]},
                {"name": "Other", "endpoints": [1, 2]},
                {"name": "other", "endpoints": [3]},
                {"name": " ", "endpoints": [3]},
            ]
        }
    )
    assert ask(app_map) == {"Two lines": ["/a"], "Other": ["/b", "/c"]}


def test_many_endpoints_take_several_calls(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse(*[f"/{a}{b}/z" for a in "abcdefghijkl" for b in "abcdefghij"])
    llm.contents = [answer(First=[1]), answer(first=[1], Second=[2])]
    found = ask(app_map)
    assert {name: len(paths) for name, paths in found.items()} == {
        "First": 2,
        "Second": 1,
    }
    assert "- First\n" in llm.requests[1]["messages"][1]["content"]


def test_what_arrived_survives_a_failure(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse(*[f"/{a}{b}/z" for a in "abcdefghijkl" for b in "abcdefghij"])
    llm.contents = [answer(First=[1]), "nonsense"]
    assert app_map.client.post(where(app_map)).status_code == 502
    assert list(shape(app_map.client.get(where(app_map)).json())) == ["First"]


def test_offline(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/a", "/b")
    llm.offline = True
    response = app_map.client.post(where(app_map))
    assert response.status_code == 503
    assert "not reachable" in response.json()["detail"]
    assert app_map.areas() == {"shop.example.com": ["/a", "/b"]}


def test_rules_that_leave_no_room(app_map: Map, llm: FakeLLM) -> None:
    app_map.browse("/a", "/b")
    body = {
        "program_rules": "x" * 90_000,
        "rules": [{"pattern": "*.example.com", "classification": "in_scope"}],
    }
    app_map.client.put(app_map.url.replace("/map/", "/scope/"), json=body)
    response = app_map.client.post(where(app_map))
    assert response.status_code == 422
    assert "program rules leave no room" in response.json()["detail"]
    assert llm.requests == []


def test_settings(client: TestClient) -> None:
    default = client.get("/api/v1/llm/settings").json()
    assert default["context_tokens"] == 32_768
    chosen = {"base_url": "http://ai.test:1", "model": "m", "context_tokens": 8192}
    assert client.put("/api/v1/llm/settings", json=chosen).json() == chosen
    assert client.get("/api/v1/llm/settings").json() == chosen
    for wrong in ({"base_url": "ai.test"}, {"model": ""}, {"context_tokens": 10}):
        response = client.put("/api/v1/llm/settings", json=chosen | wrong)
        assert response.status_code == 422


@pytest.mark.parametrize(
    ("change", "state"),
    [
        ({}, "ready"),
        ({"models": ["another"]}, "no_model"),
        ({"offline": True}, "unreachable"),
        ({"status": 500}, "error"),
    ],
)
def test_status(
    client: TestClient, llm: FakeLLM, change: dict[str, Any], state: str
) -> None:
    vars(llm).update(change)
    assert client.get("/api/v1/llm/status").json()["state"] == state
