import pytest

from app.models import Classification, ScopeRuleInput, Verdict
from app.scope import InvalidPattern, evaluate, is_written_in, parse_pattern


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("API.Example.com.", "api.example.com"),
        ("https://example.com/", "example.com"),
        ("https://example.com/App/*", "example.com/App/*"),
        ("*.example.com/*", "*.example.com"),
        ("example.com:8443", "example.com:8443"),
        ("10.0.0.0/24", "10.0.0.0/24"),
        ("/admin/*", "/admin/*"),
        ("localhost", "localhost"),
    ],
)
def test_parse_normalizes(raw: str, expected: str) -> None:
    assert str(parse_pattern(raw)) == expected


@pytest.mark.parametrize(
    "raw", ["", "*", "*.*", "*.com", "/", "/*", "two words", "a..b", "x.com:99999"]
)
def test_parse_rejects(raw: str) -> None:
    with pytest.raises(InvalidPattern):
        parse_pattern(raw)


def verdict(url: str, *rules: tuple[str, str]) -> Verdict:
    parsed = [
        ScopeRuleInput(pattern=p, classification=Classification(f"{c}"))
        for p, c in rules
    ]
    return evaluate(parsed, url)[0]


IN, OUT, UNCLASSIFIED = "in_scope", "out_of_scope", "unclassified"
SHOP = [
    ("*.shop.example.com", IN),
    ("api.example.com", IN),
    ("example.com/app", IN),
    ("10.0.0.0/24", IN),
    ("blog.shop.example.com", OUT),
    ("/admin/*", OUT),
    ("payments.example.com", UNCLASSIFIED),
]


@pytest.mark.parametrize(
    "url",
    [
        "https://www.shop.example.com/cart",
        "https://a.b.shop.example.com/",
        "https://API.example.com/v1?next=/admin/",
        "api.example.com",
        "https://example.com/app/settings",
        "http://10.0.0.7/",
        "https://api.example.com/administrator",
    ],
)
def test_in_scope(url: str) -> None:
    assert verdict(url, *SHOP) == Verdict.in_scope


@pytest.mark.parametrize(
    "url",
    [
        "https://blog.shop.example.com/post",  # exclusion beats the wildcard
        "https://shop.example.com/",  # a wildcard does not cover the bare domain
        "https://example.com/",  # only /app is listed
        "https://example.com/application",
        "https://other.test/",
        "https://payments.example.com/",  # unclassified is not in scope
        "https://api.example.com/admin",
        "https://api.example.com/admin/users",
        "https://api.example.com/ADMIN/users",
        "https://api.example.com/x/../admin/users",
        "https://api.example.com/%61dmin/users",
        "https://api.example.com//admin/users",
        "https://api.example.com.evil.test/",
        "https://api.example.com@evil.test/",
        "http://10.0.1.7/",
    ],
)
def test_out_of_scope(url: str) -> None:
    assert verdict(url, *SHOP) == Verdict.out_of_scope


def test_in_scope_path_without_host_applies_to_in_scope_hosts_only() -> None:
    rules = [("example.com/app", IN), ("/api", IN)]
    assert verdict("https://example.com/api/v1", *rules) == Verdict.in_scope
    assert verdict("https://example.com/other", *rules) == Verdict.out_of_scope
    assert verdict("https://other.test/api/v1", *rules) == Verdict.out_of_scope


def test_port_restricts_the_match() -> None:
    rule = ("example.com:8443", IN)
    assert verdict("https://example.com:8443/", rule) == Verdict.in_scope
    assert verdict("https://example.com/", rule) == Verdict.out_of_scope


@pytest.mark.parametrize(
    ("pattern", "text", "expected"),
    [
        ("example.com", "Test example.com, please.", True),
        ("example.com", "Go to https://example.com/ now", True),
        ("example.com", "only shop.example.com", False),
        ("example.com", "only *.example.com", False),
        ("example.com", "mail security@example.com", False),
        ("example.com", "only example.com/app", False),
        ("example.com", "example.com.", True),
        ("/admin/*", "not example.com/admin/*", False),
        ("/admin/*", "not /admin/* anywhere", True),
    ],
)
def test_is_written_in(pattern: str, text: str, expected: bool) -> None:
    assert is_written_in(pattern, text) is expected
