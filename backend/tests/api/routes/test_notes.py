from typing import Any

import pytest

from tests.api.routes.test_app_map import Map, app_map
from tests.api.routes.test_exchanges import url
from tests.api.routes.test_filter import save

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
