import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import httpx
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

from app.api.deps import get_llm  # noqa: E402
from app.burp import Burp, get_burp  # noqa: E402
from app.burp.extension import ExtensionClient  # noqa: E402
from app.burp.mcp import McpClient  # noqa: E402
from app.core.db import engine  # noqa: E402
from app.llm import LLMClient  # noqa: E402
from app.main import app  # noqa: E402
from app.models import LLMSettings, Project  # noqa: E402
from tests.fake_burp import FakeBurp  # noqa: E402
from tests.fake_extension import FakeExtension  # noqa: E402

# Nothing listens on port 9: a test that wants Burp asks for a fixture.
NOWHERE = "http://127.0.0.1:9"


class FakeLLM:
    """OpenAI-compatible endpoint with a canned answer, at the HTTP level."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.content: str = '{"patterns": []}'
        self.finish_reason = "stop"
        self.status = 200
        self.offline = False
        # One answer per call, when set; `content` after they run out.
        self.contents: list[str] = []
        self.models = ["test-model"]
        self.loaded_context: int | None = None

    def propose(self, *patterns: tuple[str, str]) -> None:
        items = [{"pattern": p, "classification": c} for p, c in patterns]
        self.content = json.dumps({"patterns": items})

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.offline:
            raise httpx.ConnectError("connection refused", request=request)
        if request.url.path == "/v1/models":
            data = [{"id": name} for name in self.models]
            return httpx.Response(self.status, json={"data": data})
        if request.url.path == "/api/ps":
            if self.loaded_context is None:
                return httpx.Response(404)
            loaded = {"name": "test-model", "context_length": self.loaded_context}
            return httpx.Response(200, json={"models": [loaded]})
        assert request.url.path == "/v1/chat/completions"
        self.requests.append(json.loads(request.content))
        content = self.contents.pop(0) if self.contents else self.content
        message = {"role": "assistant", "content": content}
        choice = {"message": message, "finish_reason": self.finish_reason}
        return httpx.Response(self.status, json={"choices": [choice]})


@pytest.fixture(autouse=True)
def clean_database() -> Generator[None]:
    yield
    with Session(engine) as session:
        session.execute(delete(Project))
        session.execute(delete(LLMSettings))
        session.commit()


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def burp() -> Generator[FakeBurp]:
    """A running fake Burp with the official MCP server, wired to the app."""
    fake = FakeBurp()
    with fake.serve():
        app.dependency_overrides[get_burp] = lambda: Burp(
            ExtensionClient(NOWHERE), McpClient(fake.url)
        )
        yield fake


@pytest.fixture
def extension(burp: FakeBurp) -> Generator[FakeExtension]:
    """The same Burp, with our extension too."""
    fake = FakeExtension()
    with fake.serve():
        app.dependency_overrides[get_burp] = lambda: Burp(
            ExtensionClient(fake.url), McpClient(burp.url)
        )
        yield fake


@pytest.fixture
def client(llm: FakeLLM) -> Generator[TestClient]:
    app.dependency_overrides[get_llm] = lambda: LLMClient(
        "http://llm.test", "test-model", transport=httpx.MockTransport(llm.handle)
    )
    app.dependency_overrides.setdefault(
        get_burp, lambda: Burp(ExtensionClient(NOWHERE), McpClient(NOWHERE))
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
