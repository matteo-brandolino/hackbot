from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeLLM

RULES_TEXT = """\
In scope
  *.shop.example.com
  api.example.com

Out of scope
  blog.shop.example.com
  /admin/*

Please do not test payments.example.com. No automated scanners.
"""


@pytest.fixture
def scope_url(client: TestClient) -> str:
    project = client.post("/api/v1/projects/", json={"name": "acme"}).json()
    return f"/api/v1/projects/{project['id']}/scope/"


def rule(pattern: str, classification: str) -> dict[str, str]:
    return {"pattern": pattern, "classification": classification}


def check(client: TestClient, scope_url: str, url: str) -> dict[str, Any]:
    response = client.post(f"{scope_url}check", json={"url": url})
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def test_without_scope_nothing_is_marked(client: TestClient, scope_url: str) -> None:
    scope = client.get(scope_url).json()
    assert scope == {"program_rules": "", "confirmed_at": None, "rules": []}
    result = check(client, scope_url, "https://anything.test/")
    assert result == {"verdict": "no_scope", "pattern": None}


def test_extract_proposes_without_taking_effect(
    client: TestClient, scope_url: str, llm: FakeLLM
) -> None:
    llm.propose(
        ("*.shop.example.com", "in_scope"),
        ("https://API.example.com", "in_scope"),
        ("/admin/*", "out_of_scope"),
        ("payments.example.com", "unclassified"),
    )
    response = client.post(f"{scope_url}extract", json={"program_rules": RULES_TEXT})
    assert response.status_code == 200
    assert response.json()["proposals"] == [
        {**rule("*.shop.example.com", "in_scope"), "warning": None},
        {**rule("api.example.com", "in_scope"), "warning": None},
        {**rule("/admin/*", "out_of_scope"), "warning": None},
        {**rule("payments.example.com", "unclassified"), "warning": None},
    ]

    sent = llm.requests[0]
    assert sent["model"] == "test-model"
    assert sent["messages"][-1] == {"role": "user", "content": RULES_TEXT}

    scope = client.get(scope_url).json()
    assert scope["program_rules"] == RULES_TEXT
    assert scope["confirmed_at"] is None
    assert scope["rules"] == []
    verdict = check(client, scope_url, "https://api.example.com/")["verdict"]
    assert verdict == "no_scope"


def test_extract_distrusts_the_model(
    client: TestClient, scope_url: str, llm: FakeLLM
) -> None:
    llm.propose(
        ("example.com", "in_scope"),  # only subdomains are written
        ("invented.test", "out_of_scope"),
        ("all subdomains", "in_scope"),
        ("api.example.com", "in_scope"),
        ("api.example.com", "out_of_scope"),
    )
    response = client.post(f"{scope_url}extract", json={"program_rules": RULES_TEXT})
    assert response.json()["proposals"] == [
        {**rule("example.com", "unclassified"), "warning": "not_in_text"},
        {**rule("invented.test", "out_of_scope"), "warning": "not_in_text"},
        {**rule("all subdomains", "unclassified"), "warning": "invalid"},
        {**rule("api.example.com", "unclassified"), "warning": "conflicting"},
    ]


def test_confirm_edit_and_remove(client: TestClient, scope_url: str) -> None:
    rules = [rule("*.example.com", "in_scope"), rule("/admin/*", "out_of_scope")]
    body = {"program_rules": RULES_TEXT, "rules": rules}
    scope = client.put(scope_url, json=body).json()
    assert scope["rules"] == rules
    assert scope["confirmed_at"] is not None
    assert check(client, scope_url, "https://www.example.com/") == {
        "verdict": "in_scope",
        "pattern": "*.example.com",
    }
    assert check(client, scope_url, "https://www.example.com/admin/x") == {
        "verdict": "out_of_scope",
        "pattern": "/admin/*",
    }

    # Editing replaces the whole set.
    client.put(scope_url, json={"rules": [rule("other.test", "in_scope")]})
    assert check(client, scope_url, "https://www.example.com/") == {
        "verdict": "out_of_scope",
        "pattern": None,
    }

    removed = client.delete(scope_url).json()
    assert removed == {"program_rules": "", "confirmed_at": None, "rules": []}


def test_extracting_again_keeps_the_confirmed_scope(
    client: TestClient, scope_url: str, llm: FakeLLM
) -> None:
    confirmed = [rule("example.com", "in_scope")]
    client.put(scope_url, json={"rules": confirmed})
    llm.propose(("api.example.com", "in_scope"))
    client.post(f"{scope_url}extract", json={"program_rules": RULES_TEXT})
    assert client.get(scope_url).json()["rules"] == confirmed


@pytest.mark.parametrize(
    ("rules", "message"),
    [
        ([], "at least one host"),
        ([rule("example.com", "unclassified")], "at least one host"),
        ([rule("/api/*", "in_scope")], "at least one host"),
        ([rule("not a host", "in_scope")], "not a valid"),
        (
            [rule("example.com", "in_scope"), rule("EXAMPLE.com", "out_of_scope")],
            "listed twice",
        ),
    ],
)
def test_confirm_rejects(
    client: TestClient, scope_url: str, rules: list[dict[str, str]], message: str
) -> None:
    response = client.put(scope_url, json={"rules": rules})
    assert response.status_code == 422
    assert message in response.json()["detail"]
    assert client.get(scope_url).json()["confirmed_at"] is None


def test_offline_ai_keeps_the_text_and_manual_entry_works(
    client: TestClient, scope_url: str, llm: FakeLLM
) -> None:
    llm.offline = True
    response = client.post(f"{scope_url}extract", json={"program_rules": RULES_TEXT})
    assert response.status_code == 503
    assert "not reachable" in response.json()["detail"]
    assert client.get(scope_url).json()["program_rules"] == RULES_TEXT

    manual = client.put(scope_url, json={"rules": [rule("example.com", "in_scope")]})
    assert manual.status_code == 200


@pytest.mark.parametrize(
    "broken",
    [
        {"content": "Sure! Here are the patterns"},
        {"content": '{"patterns": [{"pattern": 3}]}'},
        {"content": "[]"},
        {"finish_reason": "length"},
        {"status": 404},
    ],
)
def test_unusable_ai_answer(
    client: TestClient, scope_url: str, llm: FakeLLM, broken: dict[str, Any]
) -> None:
    vars(llm).update(broken)
    response = client.post(f"{scope_url}extract", json={"program_rules": RULES_TEXT})
    assert response.status_code == 502


def test_check_rejects_what_is_not_a_url(client: TestClient, scope_url: str) -> None:
    client.put(scope_url, json={"rules": [rule("example.com", "in_scope")]})
    for url in ("https://", "http://[bad", "http://example.com:99999/"):
        response = client.post(f"{scope_url}check", json={"url": url})
        assert response.status_code == 422
