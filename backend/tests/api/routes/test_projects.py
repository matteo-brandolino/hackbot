import uuid

from fastapi.testclient import TestClient

URL = "/api/v1/projects/"


def test_create_list_and_open(client: TestClient) -> None:
    assert client.get(URL).json() == {"data": [], "count": 0}

    first = client.post(URL, json={"name": "  acme  "})
    assert first.status_code == 201
    second = client.post(URL, json={"name": "portswigger lab"}).json()

    listed = client.get(URL).json()
    assert [p["name"] for p in listed["data"]] == ["portswigger lab", "acme"]

    opened = client.get(f"{URL}{second['id']}").json()
    assert opened == second
    assert opened["scope_confirmed_at"] is None


def test_name_is_required(client: TestClient) -> None:
    assert client.post(URL, json={"name": ""}).status_code == 422
    assert client.post(URL, json={"name": "   "}).status_code == 422


def test_delete_takes_the_scope_with_it(client: TestClient) -> None:
    project = client.post(URL, json={"name": "acme"}).json()
    other = client.post(URL, json={"name": "other"}).json()
    rules = [{"pattern": "example.com", "classification": "in_scope"}]
    for p in (project, other):
        scope = client.put(f"{URL}{p['id']}/scope/", json={"rules": rules})
        assert scope.status_code == 200

    assert client.delete(f"{URL}{project['id']}").status_code == 200

    assert client.get(f"{URL}{project['id']}").status_code == 404
    assert client.get(f"{URL}{other['id']}").json()["scope_counts"]["in_scope"] == 1


def test_unknown_project(client: TestClient) -> None:
    missing = f"{URL}{uuid.uuid4()}"
    assert client.get(missing).status_code == 404
    assert client.delete(missing).status_code == 404
    assert client.get(f"{missing}/scope/").status_code == 404
