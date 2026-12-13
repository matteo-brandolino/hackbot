import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from tests.utils.item import create_random_item


def test_create_item(client: TestClient) -> None:
    data = {"title": "Foo", "description": "Fighters"}
    response = client.post(f"{settings.API_V1_STR}/items/", json=data)
    assert response.status_code == 200
    content = response.json()
    assert content["title"] == data["title"]
    assert content["description"] == data["description"]
    assert "id" in content
    assert "created_at" in content


def test_read_item(client: TestClient, db: Session) -> None:
    item = create_random_item(db)
    response = client.get(f"{settings.API_V1_STR}/items/{item.id}")
    assert response.status_code == 200
    content = response.json()
    assert content["title"] == item.title
    assert content["description"] == item.description
    assert content["id"] == str(item.id)


def test_read_item_not_found(client: TestClient) -> None:
    response = client.get(f"{settings.API_V1_STR}/items/{uuid.uuid4()}")
    assert response.status_code == 404


def test_read_items(client: TestClient, db: Session) -> None:
    create_random_item(db)
    create_random_item(db)
    response = client.get(f"{settings.API_V1_STR}/items/")
    assert response.status_code == 200
    content = response.json()
    assert len(content["data"]) >= 2
    assert content["count"] >= 2


def test_update_item(client: TestClient, db: Session) -> None:
    item = create_random_item(db)
    data = {"title": "Updated title", "description": "Updated description"}
    response = client.put(f"{settings.API_V1_STR}/items/{item.id}", json=data)
    assert response.status_code == 200
    content = response.json()
    assert content["title"] == data["title"]
    assert content["description"] == data["description"]


def test_delete_item(client: TestClient, db: Session) -> None:
    item = create_random_item(db)
    response = client.delete(f"{settings.API_V1_STR}/items/{item.id}")
    assert response.status_code == 200
    content = response.json()
    assert content["message"] == "Item deleted successfully"
