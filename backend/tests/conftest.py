from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import PostgresDsn
from sqlalchemy import create_engine, make_url, text
from sqlmodel import Session, delete

from app.core.config import settings


def _use_test_database() -> None:
    """Point the settings at `<database>_test`, creating and migrating it."""
    url = make_url(str(settings.DATABASE_URL))
    name = f"{url.database}_test"

    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        query = text("SELECT 1 FROM pg_database WHERE datname = :name")
        if not connection.scalar(query, {"name": name}):
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()

    test_url = url.set(database=name).render_as_string(hide_password=False)
    settings.DATABASE_URL = PostgresDsn(test_url)
    command.upgrade(Config(Path(__file__).parents[1] / "alembic.ini"), "head")


# Must run before app.core.db is imported: it builds the engine at import time.
_use_test_database()

from app.core.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Item  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def db() -> Generator[Session]:
    with Session(engine) as session:
        yield session
        session.execute(delete(Item))
        session.commit()


@pytest.fixture(scope="module")
def client() -> Generator[TestClient]:
    with TestClient(app) as c:
        yield c
