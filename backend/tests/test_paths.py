import pytest

from app.paths import (
    InvalidTemplate,
    area_prefixes,
    is_static,
    matches,
    parameters,
    parse_template,
    specificity,
    templates,
)


def template(path: str, *others: str) -> str:
    return templates(("h", p) for p in (path, *others))["h", path]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/", "/"),
        ("", "/"),
        ("/user/123", "/user/{id}"),
        ("/user/123/", "/user/{id}"),
        ("//user//123?x=/9", "/user/{id}"),
        ("/o/6f9619ff-8b86-d011-b42d-00c04fc964ff", "/o/{uuid}"),
        ("/o/507f1f77bcf86cd799439011", "/o/{hash}"),
        ("/day/2026-12-15", "/day/{date}"),
        ("/u/ann%40mail.test", "/u/{email}"),
        ("/order-10293/items", "/{id}/items"),
        ("/reset/dGhpc0lzQVRva2VuMTIz", "/reset/{token}"),
        ("/files/123.json", "/files/{id}.json"),
        ("/js/main.4f3a9c2b.js", "/js/main.{hash}.js"),
        ("/a;jsessionid=12AB/b", "/a/b"),
        # What must stay readable
        ("/api/v1/users", "/api/v1/users"),
        ("/oauth2/token", "/oauth2/token"),
        ("/reset-password", "/reset-password"),
        ("/deadbeefdeadbeef", "/deadbeefdeadbeef"),
        ("/getUserAccountInformation", "/getUserAccountInformation"),
        ("/js/jquery.min.js", "/js/jquery.min.js"),
        ("/.well-known/security.txt", "/.well-known/security.txt"),
        ("/a%2Fb", "/a%2Fb"),
    ],
)
def test_shapes(path: str, expected: str) -> None:
    assert template(path) == expected


def test_many_slugs_are_one_parameter() -> None:
    slugs = [f"/products/red-shoe-{n}x/reviews" for n in range(8)]
    found = templates(("h", p) for p in [*slugs, "/products/search"])
    assert {found["h", p] for p in slugs} == {"/products/{slug}/reviews"}
    assert found["h", "/products/search"] == "/products/search"
    assert template(*slugs[:7]) == slugs[0]


def test_many_words_stay_separate() -> None:
    """An API with many resources is not a parameter."""
    words = [f"/api/{word}" for word in "a b c d e f g h i j k l m n".split()]
    assert set(templates(("h", p) for p in words).values()) == set(words)


def test_hosts_are_judged_apart() -> None:
    found = templates((f"h{n}", f"/p/x-{n}y") for n in range(9))
    assert found["h1", "/p/x-1y"] == "/p/x-1y"


def test_matching() -> None:
    assert matches("/u/{name}", "/u/alice/?q=1")
    assert not matches("/u/{name}", "/u/alice/posts")
    assert not matches("/a.b", "/aXb")
    assert parameters("/u/{n}/p/{id}.json", "/u/al/p/7.json?x=1") == [
        ("n", "al"),
        ("id", "7"),
    ]
    assert specificity("/u/me") > specificity("/u/{id}")


def test_templates_by_hand() -> None:
    assert parse_template(" /u//{id}/ ") == "/u/{id}"
    for wrong in ("", "u", "/u?x=1", "/u/{id", "/u/{}", "/u/{a/b}", "/u x"):
        with pytest.raises(InvalidTemplate):
            parse_template(wrong)


@pytest.mark.parametrize(
    ("method", "path", "static"),
    [
        ("GET", "/js/app.js", True),
        ("GET", "/js/app.{hash}.JS?v=1.2-a", True),
        ("GET", "/logo.svg?1699999999", True),
        ("GET", "/js/geolocate.js?callback=set", False),
        ("GET", "/app.js?v=1&user=2", False),
        ("POST", "/logo.png", False),
        ("GET", "/post/comment", False),
        ("GET", "/data.json", False),
        ("GET", "/js", False),
    ],
)
def test_static_files(method: str, path: str, static: bool) -> None:
    assert is_static(method, path) is static


def test_areas() -> None:
    def prefixes(*paths: str) -> list[str]:
        found = area_prefixes(("h", p) for p in paths)
        return [found["h", p] for p in paths]

    assert prefixes("/api/v1/users", "/api/v2/users/{id}") == ["users", "users"]
    assert prefixes("/login", "/about", "/") == ["", "", ""]
    alone = area_prefixes([("h", "/user/{id}")], {("h", "user")})
    assert alone == {("h", "/user/{id}"): "user"}
    assert prefixes("/{id}/a", "/{id}/b") == ["", ""]
    assert prefixes("/en-US/shop/a", "/shop/b") == ["shop", "shop"]
