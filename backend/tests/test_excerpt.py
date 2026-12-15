import json

from app.excerpt import reduce_message

HTML = "HTTP/2 200 OK\r\nContent-Type: text/html\r\n\r\n"
JSON = "HTTP/2 200 OK\r\nContent-Type: application/json\r\n\r\n"


def test_what_fits_is_untouched() -> None:
    short = reduce_message(JSON + '{"a":  1}', 1000)
    assert short.text.endswith('\n\n{"a":  1}')
    assert short.left_out == []


def test_json_keeps_its_shape() -> None:
    users = [{"id": n, "role": "member", "bio": "b" * 400} for n in range(900)]
    raw = JSON + json.dumps({"total": 900, "users": users, "next": "/p/2"})
    short = reduce_message(raw, 4000)
    data = json.loads(short.text.partition("\n\n")[2])
    assert (data["total"], data["next"]) == (900, "/p/2")
    assert data["users"][0]["role"] == "member"
    left = 900 - (len(data["users"]) - 1)
    assert data["users"][-1] == f"[… {left} more items]"
    assert f"{left} list items (body)" in short.left_out
    assert len(short.text.encode()) <= 4000


def test_html_keeps_what_matters() -> None:
    page = (
        "<html><head><style>.x{color:red}</style></head><body>"
        + "<div class='row'><p>filler</p></div>" * 3000
        + "<!-- TODO remove /debug --><a class='b' href='/admin'>Admin</a>"
        + "<form action='/pay' method='post'><input type='hidden' name='role' "
        + "value='user'></form><script src='/app.js'></script>"
        + "<script>const key = 'k1'</script></body></html>"
    )
    short = reduce_message(HTML + page, 3000)
    for kept in (
        '<form action="/pay" method="post">',
        '<input type="hidden" name="role" value="user">',
        "/admin",
        "TODO remove /debug",
        '<script src="/app.js">',
        "const key = 'k1'",
    ):
        assert kept in short.text
    assert "color:red" not in short.text
    assert "the layout of the page (body)" in short.left_out
    assert len(short.text.encode()) <= 3100


def test_other_text_keeps_both_ends() -> None:
    raw = "HTTP/2 200 OK\r\n\r\nSTART" + "è" * 9000 + "END"
    short = reduce_message(raw, 1000)
    assert "START" in short.text
    assert short.text.endswith("END")
    assert "bytes left out" in short.text
    assert len(short.text.encode()) <= 1000


def test_broken_json_is_text() -> None:
    short = reduce_message(JSON + '{"a": [' + "1," * 5000, 1000)
    assert "bytes in the middle (body)" in short.left_out[0]


def test_json_nested_too_deep() -> None:
    assert reduce_message(JSON + "[" * 200_000, 1000).left_out


def test_long_headers() -> None:
    short = reduce_message("GET / HTTP/2\r\nCookie: " + "c" * 5000 + "\r\n\r\n", 9000)
    assert "4,408 more characters" in short.text
    assert short.left_out == ["the end of 1 long header lines"]
