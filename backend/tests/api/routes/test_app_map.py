from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, col, update

from app.app_map import main
from app.core.db import engine
from app.models import Exchange
from tests.api.routes.test_exchanges import sync, url
from tests.api.routes.test_exchanges_extension import HEAD, get
from tests.api.routes.test_filter import save, scope
from tests.fake_extension import FakeExtension

__all__ = ["url"]  # the fixture


class Map:
    """The map API of one project, in the words of the tests."""

    def __init__(self, client: TestClient, url: str, burp: FakeExtension) -> None:
        self.client, self.exchanges, self.burp = client, url, burp
        self.url = url.replace("/exchanges/", "/map/")

    def browse(self, *paths: str, host: str = "shop.example.com") -> None:
        for path in paths:
            self.burp.capture(get(path, host), HEAD, host=host)
        sync(self.client, self.exchanges)

    def read(self) -> Any:
        return self.client.get(self.url).json()

    def areas(self) -> dict[str, list[str]]:
        data = self.read()
        found = {a["name"]: [e["path"] for e in a["endpoints"]] for a in data["areas"]}
        if data["loose"]:
            found["-"] = [e["path"] for e in data["loose"]]
        return found

    def endpoint(self, path: str) -> Any:
        data = self.read()
        groups = [a["endpoints"] for a in data["areas"]]
        everything = sum(groups, data["loose"] + data["removed"])
        return next(e for e in everything if e["path"] == path)

    def area_id(self, name: str) -> str:
        return next(str(a["id"]) for a in self.read()["areas"] if a["name"] == name)

    def patch(self, current: str, /, **body: Any) -> Any:
        where = f"{self.url}endpoints/{self.endpoint(current)['id']}"
        return self.client.patch(where, json=body)


@pytest.fixture
def app_map(client: TestClient, url: str, extension: FakeExtension) -> Map:
    return Map(client, url, extension)


def test_traffic_becomes_a_map(app_map: Map) -> None:
    app_map.browse("/user/1", "/user/2?tab=a", "/user/1", "/user/list", "/login", "/")
    assert app_map.areas() == {
        "shop.example.com": ["/", "/login"],
        "/user": ["/user/list", "/user/{id}"],
    }
    user = app_map.endpoint("/user/{id}")
    assert (user["hits"], user["methods"]) == (3, ["GET"])
    assert user["scope"] == "no_scope"


def test_static_files_are_apart_and_last(app_map: Map) -> None:
    script = b"HTTP/2 200 OK\r\nContent-Type: text/javascript\r\n\r\nx"
    for path in ("/js/a.js", "/js/b.js?v=2", "/js/geo.js?callback=f", "/img/x.svg"):
        app_map.burp.capture(get(path), script)
    app_map.browse("/js/page.js", "/shop/1", "/shop/cart")  # page.js is JSON
    assert app_map.areas() == {
        "/js": ["/js/geo.js", "/js/page.js"],
        "/shop": ["/shop/cart", "/shop/{id}"],
        "Static files": ["/img/x.svg", "/js/a.js", "/js/b.js"],
    }
    assert [a["static"] for a in app_map.read()["areas"]] == [False, False, True]

    # It turns out to take parameters.
    app_map.burp.capture(get("/js/a.js?user=1"), script)
    app_map.browse()
    assert "/js/a.js" in app_map.areas()["/js"]


def test_detail(app_map: Map) -> None:
    request = (
        b"POST /user/7?draft=1 HTTP/2\r\nHost: shop.example.com\r\n"
        b'Content-Type: application/json\r\n\r\n{"role": "admin", "age": 3}'
    )
    app_map.burp.capture(request, HEAD)
    app_map.browse("/user/8")
    user = app_map.endpoint("/user/{id}")
    detail = app_map.client.get(f"{app_map.url}endpoints/{user['id']}").json()
    assert detail["methods"] == ["GET", "POST"]
    assert detail["parameters"] == [
        {"place": "path", "name": "id", "values": ["8", "7"]},
        {"place": "query", "name": "draft", "values": ["1"]},
        {"place": "body", "name": "role", "values": ["admin"]},
        {"place": "body", "name": "age", "values": ["3"]},
    ]
    listed = app_map.client.get(
        app_map.exchanges, params={"endpoint_id": user["id"]}
    ).json()
    assert [e["path"] for e in listed["data"]] == ["/user/8", "/user/7?draft=1"]
    one = app_map.client.get(app_map.exchanges + listed["data"][0]["id"]).json()
    assert one["endpoint_id"] == user["id"]


def test_scope_marks(app_map: Map) -> None:
    app_map.browse("/a/1", "/a/x", "/b")
    app_map.browse("/", host="other.test")
    scope(app_map.client, app_map.exchanges, "shop.example.com/a")
    marks = {
        path: app_map.endpoint(path)["scope"] for path in ("/a/{id}", "/a/x", "/b", "/")
    }
    assert marks == {
        "/a/{id}": "in_scope",
        "/a/x": "in_scope",
        "/b": "out_of_scope",
        "/": "out_of_scope",
    }
    scope(app_map.client, app_map.exchanges, "shop.example.com/a/1", "other.test")
    assert app_map.endpoint("/a/x")["scope"] == "out_of_scope"
    assert app_map.endpoint("/")["scope"] == "in_scope"
    app_map.client.delete(app_map.exchanges.replace("/exchanges/", "/scope/"))
    assert app_map.endpoint("/b")["scope"] == "no_scope"


def test_an_endpoint_can_be_partly_in_scope(app_map: Map) -> None:
    app_map.browse("/a/1", "/a/2")
    scope(app_map.client, app_map.exchanges, "shop.example.com/a/1")
    assert app_map.endpoint("/a/{id}")["scope"] == "mixed"


def test_noise_is_not_on_the_map(app_map: Map) -> None:
    app_map.browse("/a", "/b")
    save(app_map.client, app_map.exchanges, [], ["example.com"])
    assert app_map.areas() == {}
    save(app_map.client, app_map.exchanges, [], [])
    assert app_map.areas() == {"shop.example.com": ["/a", "/b"]}


def test_moves_and_names_survive(app_map: Map) -> None:
    app_map.browse("/user/1", "/user/x", "/login")
    app_map.client.post(f"{app_map.url}areas", json={"name": " Auth "})
    assert app_map.patch("/login", area_id=app_map.area_id("Auth")).status_code == 200
    users = app_map.area_id("/user")
    app_map.client.put(f"{app_map.url}areas/{users}", json={"name": "People"})
    login = app_map.endpoint("/login")["id"]

    app_map.browse("/user/y", "/about", "/login")
    expected = {
        "People": ["/user/x", "/user/y", "/user/{id}"],
        "Auth": ["/login"],
        "shop.example.com": ["/about"],
    }
    assert app_map.areas() == expected
    assert app_map.endpoint("/login")["id"] == login

    # Hidden by the filter and back.
    save(app_map.client, app_map.exchanges, [], ["example.com"])
    assert app_map.areas() == {"People": [], "Auth": []}
    save(app_map.client, app_map.exchanges, [], [])
    assert app_map.areas() == expected

    app_map.patch("/login", area_id=None)
    assert "/login" in app_map.areas()["shop.example.com"]


def test_a_deleted_area_does_not_come_back(app_map: Map) -> None:
    app_map.browse("/user/1", "/user/x", "/login")
    app_map.client.delete(f"{app_map.url}areas/{app_map.area_id('/user')}")
    app_map.browse("/user/y")
    assert app_map.areas() == {
        "shop.example.com": ["/login"],
        "-": ["/user/x", "/user/y", "/user/{id}"],
    }


def test_a_removed_endpoint_does_not_come_back(app_map: Map) -> None:
    app_map.browse("/a", "/b")
    assert app_map.patch("/a", removed=True).json()["removed"] is True
    app_map.browse("/a")
    assert app_map.areas() == {"shop.example.com": ["/b"]}
    assert [e["path"] for e in app_map.read()["removed"]] == ["/a"]
    app_map.patch("/a", removed=False)
    assert app_map.areas() == {"shop.example.com": ["/a", "/b"]}


def test_removing_a_parameter_does_not_hide_new_words(app_map: Map) -> None:
    app_map.browse(*[f"/p/item-{n}x" for n in range(8)])
    app_map.patch("/p/{slug}", removed=True)
    app_map.browse("/p/admin")
    assert app_map.endpoint("/p/admin")["hits"] == 1
    assert [e["path"] for e in app_map.read()["removed"]] == ["/p/{slug}"]


def test_a_path_written_by_hand_takes_in_what_matches(app_map: Map) -> None:
    app_map.browse("/user/alice", "/user/bob", "/user/me", "/user/alice/posts")
    alice = app_map.endpoint("/user/alice")["id"]
    assert app_map.patch("/user/alice", path="/user/{name}").json()["hits"] == 3
    app_map.browse("/user/carol")
    assert app_map.endpoint("/user/{name}")["id"] == alice
    assert app_map.endpoint("/user/{name}")["hits"] == 4
    assert app_map.areas() == {"/user": ["/user/alice/posts", "/user/{name}"]}

    # A more precise one is taken out of it again.
    body = {"host": "shop.example.com", "path": "/user/me"}
    made = app_map.client.post(f"{app_map.url}endpoints", json=body).json()
    assert made["hits"] == 1
    assert app_map.endpoint("/user/{name}")["hits"] == 3


def test_paths_that_make_no_sense_are_refused(app_map: Map) -> None:
    app_map.browse("/a", "/b")
    assert app_map.patch("/a", path="/zzz").status_code == 422
    assert app_map.patch("/a", path="nope").status_code == 422
    body = {"host": "shop.example.com", "path": "/b"}
    again = app_map.client.post(f"{app_map.url}endpoints", json=body)
    assert again.status_code == 409
    assert app_map.areas() == {"shop.example.com": ["/a", "/b"]}


def test_an_endpoint_without_traffic(app_map: Map) -> None:
    scope(app_map.client, app_map.exchanges, "*.example.com")
    body = {"host": "API.example.com", "path": "/admin/{id}"}
    made = app_map.client.post(f"{app_map.url}endpoints", json=body).json()
    assert (made["hits"], made["scope"]) == (0, "in_scope")
    app_map.browse("/admin/zoe", host="api.example.com")
    assert app_map.endpoint("/admin/{id}")["hits"] == 1


def test_slugs_merge_into_an_endpoint_that_keeps_its_place(app_map: Map) -> None:
    app_map.browse(*[f"/p/item-{n}x" for n in range(7)])
    app_map.client.post(f"{app_map.url}areas", json={"name": "Catalogue"})
    app_map.patch("/p/item-3x", area_id=app_map.area_id("Catalogue"))
    moved = app_map.endpoint("/p/item-3x")["id"]
    app_map.browse("/p/item-7x")
    assert app_map.areas() == {"Catalogue": ["/p/{slug}"]}
    slug = app_map.endpoint("/p/{slug}")
    assert (slug["id"], slug["hits"]) == (moved, 8)


def test_an_interrupted_sync_still_updates_the_map(app_map: Map) -> None:
    for path in ("/a", "/b", "/c"):
        app_map.burp.capture(get(path), HEAD)
    app_map.burp.break_after = 2
    assert app_map.client.post(f"{app_map.exchanges}sync").status_code == 502
    assert app_map.areas() == {"shop.example.com": ["/a", "/b"]}


def test_maps_are_built_at_start(app_map: Map) -> None:
    app_map.browse("/a")
    with Session(engine) as session:
        session.exec(
            update(Exchange)
            .values(endpoint_id=None)
            .where(col(Exchange.id).is_not(None))
        )
        session.commit()
    main()
    assert app_map.areas() == {"shop.example.com": ["/a"]}


def test_maps_belong_to_their_project(app_map: Map) -> None:
    app_map.browse("/a")
    other = app_map.client.post("/api/v1/projects/", json={"name": "b"}).json()["id"]
    where = f"/api/v1/projects/{other}/map/"
    endpoint = app_map.endpoint("/a")["id"]
    area = app_map.area_id("shop.example.com")
    assert app_map.client.get(where).json()["areas"] == []
    assert app_map.client.get(f"{where}endpoints/{endpoint}").status_code == 404
    renamed = app_map.client.put(f"{where}areas/{area}", json={"name": "x"})
    assert renamed.status_code == 404
