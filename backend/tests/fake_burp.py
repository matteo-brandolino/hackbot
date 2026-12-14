"""A stand-in for PortSwigger's Burp MCP server: real MCP over real HTTP.

It copies what matters of the official one (read from its source, v1.1.2): tool
name and arguments, paging, the 5,000 character cap, the refusal text, and the
check that Host is a local name.

Run it by hand to try the app without Burp:

    uv run python -m tests.fake_burp            # port 9876
"""

import json
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

import uvicorn
from mcp.server.mcpserver import MCPServer
from starlette.types import ASGIApp, Receive, Scope, Send

LIMIT = 5_000
MARKER = "... (truncated)"


def encode_item(item: dict[str, Any]) -> str:
    """Same rule as the official server: the largest string cap that fits."""
    encoded = json.dumps(item, ensure_ascii=False, separators=(",", ":"))
    if len(encoded) <= LIMIT:
        return encoded
    low, high, best = len(MARKER), len(encoded), ""
    while low <= high:
        cap = (low + high) // 2
        cut = {
            key: value[: cap - len(MARKER)] + MARKER
            if isinstance(value, str) and len(value) > cap
            else value
            for key, value in item.items()
        }
        candidate = json.dumps(cut, ensure_ascii=False, separators=(",", ":"))
        if len(candidate) <= LIMIT:
            best, low = candidate, cap + 1
        else:
            high = cap - 1
    return best


class FakeBurp:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []
        self.denied = False
        self.approval_seconds = 0.0
        self.reads: list[tuple[int, int]] = []
        self.port = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/mcp"

    def capture(
        self, request: str, response: str | None = None, notes: str = ""
    ) -> None:
        self.items.append(
            {
                "request": request.replace("\n", "\r\n"),
                "response": "<no response>"
                if response is None
                else response.replace("\n", "\r\n"),
                "notes": notes,
            }
        )

    def _tools(self) -> MCPServer:
        server = MCPServer("burp-suite", log_level="ERROR")

        def get_proxy_http_history(count: int, offset: int) -> str:
            self.reads.append((count, offset))
            time.sleep(self.approval_seconds)
            if self.denied:
                return "HTTP history access denied by Burp Suite"
            page = self.items[offset : offset + count]
            return "\n\n".join(map(encode_item, page)) or "Reached end of items"

        server.tool(structured_output=False)(get_proxy_http_history)
        return server

    def _local_only(self, app: ASGIApp) -> ASGIApp:
        async def guarded(scope: Scope, receive: Receive, send: Send) -> None:
            if scope["type"] == "http":
                host = dict(scope["headers"])[b"host"].decode()
                name, _, port = host.partition(":")
                if name not in ("localhost", "127.0.0.1") or port != str(self.port):
                    start = {"type": "http.response.start", "status": 403}
                    await send({**start, "headers": []})
                    await send({"type": "http.response.body", "body": b""})
                    return
            await app(scope, receive, send)

        return guarded

    @contextmanager
    def serve(self, port: int = 0) -> Generator[None]:
        app = self._local_only(self._tools().streamable_http_app())
        server = uvicorn.Server(
            uvicorn.Config(app, "127.0.0.1", port, log_level="error")
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        while not server.started:
            if not thread.is_alive():
                raise RuntimeError("The fake Burp did not start")
            time.sleep(0.01)
        self.port = server.servers[0].sockets[0].getsockname()[1]
        try:
            yield
        finally:
            server.should_exit = True
            server.force_exit = True
            thread.join(timeout=5)


def sample_traffic(burp: FakeBurp) -> None:
    """Invented traffic for a shop that does not exist."""
    host = "Host: shop.example.com\n"
    burp.capture(
        f"GET / HTTP/2\n{host}Accept: text/html\n\n",
        "HTTP/2 200 OK\nContent-Type: text/html; charset=utf-8\n\n"
        "<!doctype html>\n<title>Example shop</title>\n<h1>Welcome</h1>\n",
    )
    burp.capture(
        f"POST /api/v1/auth/login HTTP/2\n{host}Content-Type: application/json\n\n"
        '{"email": "hunter@example.com", "password": "not-a-real-one"}',
        "HTTP/2 200 OK\nContent-Type: application/json\n"
        "Set-Cookie: sid=0123456789abcdef; HttpOnly; Secure\n\n"
        '{"user_id": 4471, "role": "member"}',
        notes="user_id is numeric: look for IDOR",
    )
    users = [
        {"id": n, "name": f"User {n}", "role": "admin" if n == 200 else "member"}
        for n in range(1, 201)
    ]
    burp.capture(
        f"GET /api/v1/users?page=1&per_page=200 HTTP/2\n{host}"
        "Cookie: sid=0123456789abcdef\n\n",
        "HTTP/2 200 OK\nContent-Type: application/json\n\n"
        + json.dumps({"users": users}),
    )
    burp.capture(
        f"GET /api/v1/orders/1042 HTTP/2\n{host}Cookie: sid=0123456789abcdef\n\n",
        "HTTP/2 403 Forbidden\nContent-Type: application/json\n\n"
        '{"error": "not your order"}',
    )
    burp.capture(
        "GET /v2/very/deep/path/that/keeps/going/and/going/resource.json"
        "?token=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        " HTTP/1.1\nHost: static.cdn.example.net\n\n",
        "HTTP/1.1 304 Not Modified\n\n",
    )
    burp.capture(
        f"DELETE /api/v1/cart/items/7 HTTP/2\n{host}\n",
        "HTTP/2 500 Internal Server Error\nContent-Type: text/plain\n\n"
        "NullPointerException at CartService.remove",
    )
    burp.capture(f"GET /api/v1/export HTTP/2\n{host}\n")


if __name__ == "__main__":
    demo = FakeBurp()
    demo.approval_seconds = 4  # time to answer the dialog
    sample_traffic(demo)
    with demo.serve(port=9876):
        print(f"Fake Burp on {demo.url}, Ctrl+C to stop")  # noqa: T201
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
