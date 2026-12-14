"""Read Burp's proxy history through PortSwigger's official MCP server.

Read-only: the two calls made here list the tools and read the history. Burp
asks its user to approve each history read, so fewer and larger pages are better.

`HistoryItem` is what the rest of the app knows. Another source (e.g. our own
Burp extension) only has to produce the same items.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx2
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client

from app.core.config import settings

HISTORY_TOOL = "get_proxy_http_history"
# Burp may prompt once per page, hence the size.
PAGE_SIZE = 1000
_END = "Reached end of items"
_DENIED = "access denied by Burp Suite"
_TRUNCATED = "... (truncated)"
# Reading waits for a human to answer Burp's dialog.
_APPROVAL_TIMEOUT = 300


class BurpError(Exception):
    """Burp answered, but not with something usable."""


class BurpUnreachable(BurpError):
    """Nothing is listening at the configured address."""


class BurpDenied(BurpError):
    """The user declined the request in Burp."""


@dataclass(frozen=True)
class HistoryItem:
    request: str
    response: str | None
    comment: str = ""

    # Burp's MCP server caps an item at about 5,000 characters.
    @property
    def request_truncated(self) -> bool:
        return self.request.endswith(_TRUNCATED)

    @property
    def response_truncated(self) -> bool:
        return self.response is not None and self.response.endswith(_TRUNCATED)


@dataclass(frozen=True)
class History:
    items: list[HistoryItem]
    unreadable: int


def _parse_page(text: str) -> tuple[list[HistoryItem], int, int]:
    """Readable items, unreadable items and total items of one page."""
    if text.strip() == _END:
        return [], 0, 0
    if text.strip().endswith(_DENIED):
        raise BurpDenied("Access to the HTTP history was denied in Burp.")
    items: list[HistoryItem] = []
    chunks = [chunk for chunk in text.split("\n\n") if chunk.strip()]
    unreadable = 0
    for chunk in chunks:
        try:
            raw = json.loads(chunk)
            request, response = raw["request"], raw["response"]
            comment = raw.get("notes") or ""
        except ValueError, KeyError, TypeError, AttributeError:
            # Older versions of the extension cut the JSON itself.
            unreadable += 1
            continue
        if not request or request == "<no request>":
            unreadable += 1
            continue
        if response == "<no response>":
            response = None
        items.append(HistoryItem(request=request, response=response, comment=comment))
    if chunks and unreadable == len(chunks) == 1 and not text.lstrip().startswith("{"):
        raise BurpError(f"Burp answered: {text.strip()[:300]}")
    return items, unreadable, len(chunks)


def _leaves(error: BaseException) -> list[BaseException]:
    if isinstance(error, BaseExceptionGroup):
        return [leaf for inner in error.exceptions for leaf in _leaves(inner)]
    return [error]


class BurpClient:
    def __init__(self, url: str) -> None:
        self.url = url

    def check(self) -> None:
        """Raise unless Burp is there and offers its history. Needs no approval."""
        self._run(self._check, timeout=5)

    def history(self) -> History:
        """The whole proxy history, oldest first. Blocks until Burp approves."""
        return self._run(self._history, timeout=_APPROVAL_TIMEOUT)

    async def _check(self, client: Client) -> None:
        names = {tool.name for tool in (await client.list_tools()).tools}
        if HISTORY_TOOL not in names:
            raise BurpError("This MCP server has no proxy history. Is it Burp's?")

    async def _history(self, client: Client) -> History:
        items: list[HistoryItem] = []
        unreadable = offset = 0
        while True:
            result = await client.call_tool(
                HISTORY_TOOL, {"count": PAGE_SIZE, "offset": offset}
            )
            text = "\n\n".join(b.text for b in result.content if b.type == "text")
            if result.is_error:
                raise BurpError(f"Burp answered: {text[:300]}")
            page, skipped, total = _parse_page(text)
            items += page
            unreadable += skipped
            offset += total
            # A short page is the last one: asking again would prompt again.
            if total < PAGE_SIZE:
                return History(items=items, unreadable=unreadable)

    def _run[T](self, work: Callable[[Client], Awaitable[T]], timeout: float) -> T:
        try:
            return asyncio.run(self._connected(work, timeout))
        except Exception as error:
            causes = _leaves(error)
            for cause in causes:
                if isinstance(cause, BurpError):
                    raise cause from error
            for cause in causes:
                if isinstance(cause, httpx2.ConnectError | httpx2.ConnectTimeout):
                    raise BurpUnreachable(
                        f"Burp is not reachable at {self.url}. Start Burp and tick "
                        "Enabled in its MCP tab."
                    ) from error
            for cause in causes:
                if isinstance(cause, TimeoutError | httpx2.TimeoutException):
                    raise BurpError(
                        "Burp did not answer in time. Is an approval dialog open?"
                    ) from error
            for cause in causes:
                if isinstance(
                    cause, httpx2.HTTPError | httpx2.InvalidURL | MCPError | OSError
                ):
                    raise BurpError(
                        f"Burp's MCP server refused the connection: {cause}"
                    ) from error
            raise

    async def _connected[T](
        self, work: Callable[[Client], Awaitable[T]], timeout: float
    ) -> T:
        # Burp accepts only local names in Host, as a defence against web pages.
        # From a container it has another name (host.docker.internal).
        port = urlsplit(self.url).port
        host = f"localhost:{port}" if port else "localhost"
        async with (
            asyncio.timeout(timeout),
            httpx2.AsyncClient(
                headers={"Host": host},
                timeout=httpx2.Timeout(timeout, connect=3),
                trust_env=False,
            ) as http,
            Client(
                streamable_http_client(
                    self.url, http_client=http, max_sse_event_size=None
                ),
                mode="legacy",
                read_timeout_seconds=timeout,
            ) as client,
        ):
            return await work(client)


def get_burp() -> BurpClient:
    return BurpClient(settings.BURP_MCP_URL)
