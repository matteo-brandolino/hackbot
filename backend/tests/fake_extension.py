"""A stand-in for our Burp extension, with the HTTP contract of HistoryServer.java.

The Java side has its own tests, and a demo server with the real code:
see `burp-extension/README.md`.
"""

import base64
import json
import threading
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit


@dataclass
class Item:
    id: int
    time: int
    request: bytes
    response: bytes | None
    host: str = "shop.example.com"
    port: int = 443
    secure: bool = True
    comment: str = ""


class FakeExtension:
    def __init__(self) -> None:
        self.items: list[Item] = []
        self.denied = False
        self.status: Any = {"name": "hackbot-bridge", "api": 2}
        # Breaks the connection after this many lines of /items.
        self.break_after: int | None = None
        self.asked: list[int] = []
        self.port = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def capture(
        self, request: bytes, response: bytes | None = None, **more: Any
    ) -> Item:
        number = len(self.items) + 1
        item = Item(number, 1_765_700_000_123 + number, request, response, **more)
        self.items.append(item)
        return item

    @staticmethod
    def kind(response: bytes) -> str:
        head = response.partition(b"\r\n\r\n")[0]
        names = {b"html": "HTML", b"json": "JSON", b"image/png": "IMAGE_PNG"}
        return next((name for text, name in names.items() if text in head), "")

    def lines(self, path: str, query: str) -> list[dict[str, Any]]:
        if path == "/index":
            return [
                {
                    "id": i.id,
                    "time": i.time,
                    "response": i.response is not None,
                    "method": i.request.split(b" ")[0].decode(),
                    "host": i.host,
                    "port": i.port,
                    "secure": i.secure,
                    "path": i.request.split(b" ")[1].decode(),
                    "type": self.kind(i.response or b""),
                }
                for i in self.items
            ]
        ids: set[int] = set()
        for part in parse_qs(query)["ids"][0].split(","):
            first, _, last = part.partition("-")
            ids |= set(range(int(first), int(last or first) + 1))
        self.asked += sorted(ids)

        def encode(message: bytes | None) -> str | None:
            return None if message is None else base64.b64encode(message).decode()

        return [
            {
                **vars(i),
                "request": encode(i.request),
                "request_cut": False,
                "response": encode(i.response),
                "response_cut": False,
            }
            for i in self.items
            if i.id in ids
        ]

    @contextmanager
    def serve(self) -> Generator[None]:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_: Any) -> None:
                pass

            def reply(self, status: int, body: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                self.close_connection = True
                local = self.headers["Host"] == f"localhost:{fake.port}"
                if not local or "X-HackBot" not in self.headers:
                    return self.reply(400, b"{}")
                url = urlsplit(self.path)
                if url.path == "/status":
                    return self.reply(200, json.dumps(fake.status).encode())
                if fake.denied:
                    return self.reply(403, b'{"error":"Denied in Burp"}')
                self.send_response(200)
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                for number, line in enumerate(fake.lines(url.path, url.query)):
                    if url.path == "/items" and number == fake.break_after:
                        return None
                    data = json.dumps(line).encode() + b"\n"
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
                self.wfile.write(b"0\r\n\r\n")
                return None

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = server.server_port
        threading.Thread(target=server.serve_forever, args=[0.01], daemon=True).start()
        try:
            yield
        finally:
            server.shutdown()
            server.server_close()
