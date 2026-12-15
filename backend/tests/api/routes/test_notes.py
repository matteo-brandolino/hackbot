import json
from typing import Any

import pytest

from tests.api.routes.test_app_map import Map, app_map
from tests.api.routes.test_exchanges import url
from tests.api.routes.test_exchanges_extension import HEAD
from tests.api.routes.test_filter import save
from tests.conftest import FakeLLM

__all__ = ["app_map", "url"]  # the fixtures


class Notes:
    def __init__(self, app_map: Map) -> None:
        self.client = app_map.client
        self.map = app_map
        self.url = app_map.url.replace("/map/", "/notes/")
        self.project = app_map.url.split("/")[-3]

    def write(self, level: str, target_id: str, body: str) -> Any:
        note = {"level": level, "target_id": target_id, "body": body}
        response = self.client.post(self.url, json=note)
        assert response.status_code == 201, response.text
        return response.json()

    def read(self, level: str, target_id: str) -> tuple[list[str], list[str]]:
        where = {"level": level, "target_id": target_id}
        data = self.client.get(self.url, params=where).json()
        return [n["body"] for n in data["data"]], [n["body"] for n in data["related"]]

    def on_endpoint(self, path: str) -> list[str]:
        return self.read("endpoint", self.map.endpoint(path)["id"])[0]


@pytest.fixture
def notes(app_map: Map) -> Notes:
    return Notes(app_map)


def exchange_id(app_map: Map, path: str) -> str:
    data = app_map.client.get(app_map.exchanges).json()["data"]
    return next(str(e["id"]) for e in data if e["path"] == path)


def test_notes_at_every_level(app_map: Map, notes: Notes) -> None:
    app_map.browse("/user/1", "/user/list", "/about")
    area, endpoint = app_map.area_id("/user"), app_map.endpoint("/user/{id}")["id"]
    request = exchange_id(app_map, "/user/1")
    first = notes.write("project", notes.project, " **P** ")
    assert (first["body"], first["author"], first["edited_at"]) == (
        "**P**",
        "human",
        None,
    )
    assert first["created_at"]
    assert notes.write("area", area, "A")["target"] == "/user"
    assert notes.write("endpoint", endpoint, "E")["target"] == "/user/{id}"
    assert notes.write("exchange", request, "X")["target"] == "GET /user/1"

    assert notes.read("project", notes.project) == (["**P**"], ["X", "E", "A"])
    assert notes.read("area", area) == (["A"], ["X", "E"])
    assert notes.read("endpoint", endpoint) == (["E"], ["X"])
    assert notes.read("exchange", request) == (["X"], [])
    other = app_map.endpoint("/user/list")["id"]
    assert notes.read("endpoint", other) == ([], [])

    assert app_map.endpoint("/user/{id}")["notes"] == 2
    data = app_map.read()["areas"]
    assert {a["name"]: a["notes"] for a in data} == {"/user": 1, "shop.example.com": 0}


def test_edit_and_delete(notes: Notes) -> None:
    note = notes.write("project", notes.project, "one")
    where = notes.url + note["id"]
    assert notes.client.put(where, json={"body": "one"}).json()["edited_at"] is None
    edited = notes.client.put(where, json={"body": "two"}).json()
    assert (edited["body"], edited["created_at"]) == ("two", note["created_at"])
    assert edited["edited_at"]
    assert notes.client.put(where, json={"body": " \n"}).status_code == 422
    assert notes.client.delete(where).status_code == 200
    assert notes.client.delete(where).status_code == 404
    assert notes.read("project", notes.project) == ([], [])


def test_captures_of_a_request_share_their_notes(app_map: Map, notes: Notes) -> None:
    app_map.browse("/poll")
    old = exchange_id(app_map, "/poll")
    notes.write("exchange", old, "X")
    app_map.browse("/poll")
    new = exchange_id(app_map, "/poll")
    assert new != old
    assert notes.read("exchange", new) == ([], ["X"])
    assert app_map.client.get(app_map.exchanges).json()["data"][0]["notes"] == 1


def test_notes_follow_endpoints_that_merge(app_map: Map, notes: Notes) -> None:
    app_map.browse(*[f"/p/item-{n}x" for n in range(7)])
    for n in (2, 5):
        path = f"/p/item-{n}x"
        notes.write("endpoint", app_map.endpoint(path)["id"], str(n))
    app_map.browse("/p/item-7x")
    assert notes.on_endpoint("/p/{slug}") == ["2", "5"]


def test_notes_follow_a_path_written_by_hand(app_map: Map, notes: Notes) -> None:
    app_map.browse("/user/alice", "/user/bob", "/user/me")
    for name in ("alice", "bob"):
        path = f"/user/{name}"
        notes.write("endpoint", app_map.endpoint(path)["id"], name)
    app_map.patch("/user/alice", path="/user/{name}")
    assert notes.on_endpoint("/user/{name}") == ["alice", "bob"]


def test_notes_survive_the_filter(app_map: Map, notes: Notes) -> None:
    app_map.browse("/user/a", "/user/b")
    notes.write("endpoint", app_map.endpoint("/user/a")["id"], "E")
    notes.write("area", app_map.area_id("/user"), "A")
    save(app_map.client, app_map.exchanges, [], ["example.com"])
    assert notes.read("project", notes.project)[1] == ["A", "E"]
    save(app_map.client, app_map.exchanges, [], [])
    assert notes.on_endpoint("/user/a") == ["E"]
    assert notes.read("area", app_map.area_id("/user")) == (["A"], ["E"])


def test_notes_of_a_deleted_area_move_to_the_project(
    app_map: Map, notes: Notes
) -> None:
    app_map.browse("/user/a", "/user/b")
    area = app_map.area_id("/user")
    notes.write("area", area, "A")
    app_map.client.delete(f"{app_map.url}areas/{area}")
    assert notes.read("project", notes.project)[0] == [
        "From the deleted area “/user”:\n\nA"
    ]
    late = {"level": "area", "target_id": area, "body": "x"}
    assert notes.client.post(notes.url, json=late).status_code == 404


def test_notes_belong_to_their_project(app_map: Map, notes: Notes) -> None:
    app_map.browse("/a")
    endpoint = app_map.endpoint("/a")["id"]
    note = notes.write("endpoint", endpoint, "E")
    other = notes.client.post("/api/v1/projects/", json={"name": "b"}).json()["id"]
    where = f"/api/v1/projects/{other}/notes/"
    body = {"level": "endpoint", "target_id": endpoint, "body": "x"}
    assert notes.client.post(where, json=body).status_code == 404
    assert notes.client.delete(where + note["id"]).status_code == 404
    wrong = {"level": "area", "target_id": endpoint, "body": "x"}
    assert notes.client.post(notes.url, json=wrong).status_code == 404


def ask(notes: Notes, level: str, target_id: str, question: str = "") -> Any:
    body = {"level": level, "target_id": target_id, "question": question}
    return notes.client.post(f"{notes.url}ask", json=body)


def comment(text: str) -> str:
    return json.dumps({"comment": text})


def test_promoting_a_suggestion(app_map: Map, notes: Notes, llm: FakeLLM) -> None:
    app_map.browse("/a")
    request = exchange_id(app_map, "/a")
    llm.content = comment("Check **this**.")
    response = ask(notes, "exchange", request, "Is it safe?")
    assert response.status_code == 201, response.text
    note = response.json()
    assert note["body"] == "> Is it safe?\n\nCheck **this**."
    assert (note["author"], note["status"]) == ("test-model", "suggestion")
    assert note["left_out"] is None

    def counts() -> tuple[int, int]:
        endpoint = app_map.endpoint("/a")
        return endpoint["notes"], endpoint["suggested_notes"]

    assert counts() == (0, 1)
    where = notes.url + note["id"]
    assert notes.client.put(where, json={"body": "x"}).status_code == 409
    promoted = notes.client.post(f"{where}/promote").json()
    assert (promoted["author"], promoted["status"]) == ("test-model", "confirmed")
    assert counts() == (1, 0)
    assert notes.client.put(where, json={"body": "x"}).status_code == 200


def test_dismissing_a_suggestion(app_map: Map, notes: Notes, llm: FakeLLM) -> None:
    app_map.browse("/a")
    endpoint = app_map.endpoint("/a")["id"]
    llm.content = comment("Nothing here.")
    note = ask(notes, "endpoint", endpoint).json()
    assert notes.read("endpoint", endpoint)[0] == ["Nothing here."]
    assert notes.client.delete(notes.url + note["id"]).status_code == 200
    assert notes.read("endpoint", endpoint)[0] == []


def test_what_the_ai_reads(app_map: Map, notes: Notes, llm: FakeLLM) -> None:
    users = [{"id": n, "bio": "b" * 300} for n in range(2000)]
    request = b"PUT /u/7?x=1 HTTP/2\r\nHost: shop.example.com\r\n\r\n"
    app_map.burp.capture(request, HEAD + json.dumps(users).encode())
    app_map.browse("/u/8")
    rules = {
        "program_rules": "No scanners.",
        "rules": [{"pattern": "*.example.com", "classification": "in_scope"}],
    }
    notes.client.put(app_map.url.replace("/map/", "/scope/"), json=rules)
    llm.content = comment("ok")
    endpoint = app_map.endpoint("/u/{id}")["id"]
    note = ask(notes, "endpoint", endpoint, "Who am I?").json()
    system, user = (m["content"] for m in llm.requests[-1]["messages"])
    assert "No scanners." in system
    assert "Endpoint: shop.example.com/u/{id}" in user
    assert "PUT /u/7?x=1 HTTP/2" in user
    assert "GET /u/8 HTTP/" in user
    assert "Left out of this response: " in user
    assert "The tester asks: Who am I?" in user
    assert "PUT response: " in note["left_out"]
    assert "list items (body)" in note["left_out"]
    assert len(user) < 80_000


def test_asking_when_it_cannot_work(app_map: Map, notes: Notes, llm: FakeLLM) -> None:
    app_map.browse("/a")
    request = exchange_id(app_map, "/a")
    assert ask(notes, "project", notes.project).status_code == 422
    llm.content = comment(" ")
    assert ask(notes, "exchange", request).status_code == 502
    llm.offline = True
    assert ask(notes, "exchange", request).status_code == 503
    assert notes.read("exchange", request) == ([], [])
    added = {"host": "shop.example.com", "path": "/never/seen"}
    empty = notes.client.post(f"{app_map.url}endpoints", json=added).json()["id"]
    assert ask(notes, "endpoint", empty).status_code == 409


def test_suggestions_follow_endpoints_that_merge(
    app_map: Map, notes: Notes, llm: FakeLLM
) -> None:
    app_map.browse(*[f"/p/item-{n}x" for n in range(7)])
    llm.content = comment("S")
    ask(notes, "endpoint", app_map.endpoint("/p/item-2x")["id"])
    app_map.browse("/p/item-7x")
    assert notes.on_endpoint("/p/{slug}") == ["S"]
