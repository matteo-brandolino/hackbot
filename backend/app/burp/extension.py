"""Read Burp's proxy history through our own extension (`burp-extension/`).

Messages arrive whole and byte-exact. The index says what Burp has; items are
then asked for by id, so a sync transfers only what is missing.
"""

import base64
import json
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.burp.history import (
    BurpDenied,
    BurpError,
    BurpUnreachable,
    HistoryItem,
    Origin,
)

# Burp's names for the responses that are a page or data.
_DATA_TYPES = frozenset({"HTML", "JSON", "XML"})

NAME = "hackbot-bridge"
API_VERSION = 2
# Reading waits for a human to answer Burp's dialog.
_APPROVAL_TIMEOUT = 300
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


@dataclass(frozen=True)
class IndexEntry:
    origin: Origin
    has_response: bool
    method: str
    path: str
    # The response is a page or data, whatever the extension in the path says.
    is_data: bool


def _time(milliseconds: int) -> datetime:
    return _EPOCH + timedelta(milliseconds=milliseconds)


def _origin(raw: dict[str, Any]) -> Origin:
    return Origin(
        id=raw["id"],
        time=_time(raw["time"]),
        host=raw["host"],
        port=raw["port"],
        secure=raw["secure"],
    )


def _ranges(ids: Iterable[int]) -> str:
    """1, 2, 3, 7 as "1-3,7": a whole history fits in a short URL."""
    runs: list[list[int]] = []
    for number in sorted(ids):
        if runs and number == runs[-1][1] + 1:
            runs[-1][1] = number
        else:
            runs.append([number, number])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)


def _item(raw: dict[str, Any]) -> HistoryItem:
    response = raw["response"]
    return HistoryItem(
        request=base64.b64decode(raw["request"]),
        response=None if response is None else base64.b64decode(response),
        comment=raw["comment"],
        request_truncated=raw["request_cut"],
        response_truncated=raw["response_cut"],
        origin=_origin(raw),
    )


class ExtensionClient:
    def __init__(self, url: str) -> None:
        self.url = url

    def check(self) -> None:
        """Raise unless our extension is there. Needs no approval.

        Any other program on that port counts as the extension being absent.
        """
        absent = BurpUnreachable(f"The HackBot extension is not at {self.url}.")
        with self._client(timeout=5) as client:
            try:
                status = client.get("/status").json()
            except ValueError as error:
                raise absent from error
        if not isinstance(status, dict) or status.get("name") != NAME:
            raise absent
        if status.get("api") != API_VERSION:
            raise BurpError(
                "The HackBot extension in Burp is a different version from this "
                "app. Build it again and reload it in Burp."
            )

    def index(self) -> list[IndexEntry]:
        """Every item Burp has, without content. Blocks until Burp approves."""
        return [
            IndexEntry(
                origin=_origin(raw),
                has_response=raw["response"],
                method=raw["method"],
                path=raw["path"],
                is_data=raw["type"] in _DATA_TYPES,
            )
            for raw in self._lines("/index")
        ]

    def items(self, ids: Iterable[int]) -> Iterator[HistoryItem]:
        return map(_item, self._lines(f"/items?ids={_ranges(ids)}"))

    def _lines(self, path: str) -> Iterator[dict[str, Any]]:
        with (
            self._client(timeout=_APPROVAL_TIMEOUT) as client,
            client.stream("GET", path) as response,
        ):
            if response.status_code == 403:
                raise BurpDenied("Access to the HTTP history was denied in Burp.")
            if response.status_code != 200:
                raise BurpError(
                    f"The HackBot extension answered {response.status_code}."
                )
            for line in response.iter_lines():
                yield json.loads(line)

    @contextmanager
    def _client(self, timeout: float) -> Iterator[httpx.Client]:
        # The extension accepts only local names, as a defence against web pages.
        # From a container it has another name (host.docker.internal).
        headers = {"Host": f"localhost:{urlsplit(self.url).port}", "X-HackBot": "1"}
        try:
            with httpx.Client(
                base_url=self.url,
                headers=headers,
                timeout=httpx.Timeout(timeout, connect=3),
                trust_env=False,
            ) as client:
                yield client
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            raise BurpUnreachable(
                f"The HackBot extension is not at {self.url}."
            ) from error
        except httpx.TimeoutException as error:
            raise BurpError(
                "Burp did not answer in time. Is an approval dialog open?"
            ) from error
        except httpx.HTTPError as error:
            raise BurpError(
                f"Reading from the HackBot extension failed: {error}. "
                "What arrived is saved: sync again to get the rest."
            ) from error
