# 03: Burp MCP connection + raw ingest + request/response viewer

**What to build:** The hunter configures the Burp MCP server endpoint, sees live connection status, and presses **Sync** to pull the current Burp proxy history into the open project as raw exchanges. They can open any exchange and read its full raw request and response in the center inspector pane. (No dedup/noise/map yet — raw list only.)

**Blocked by:** 02

**Status:** ready-for-agent

- [x] Backend is an MCP client of the official PortSwigger Burp MCP server (streamable HTTP, configurable host/port); respects Burp's native approval gating.
- [x] Connection status shown in UI (connected / unreachable / problem). Waiting for approval is shown during a sync: Burp gives no signal to tell it from a slow answer.
- [x] **Sync** button calls `get_proxy_http_history`; exchanges stored in the project with the raw request + response as received (blobs referenced from the record). Messages the server cut are marked incomplete; full messages come with ticket 09.
- [x] Center inspector renders raw request and response for a selected exchange.
- [x] Models + migration for `exchange` (+ blob storage).
- [x] Graceful error if Burp MCP is unreachable (clear message, app still usable).
- [x] UI designed with the `impeccable` skill in the Transit-map world (inspector-centric center pane).
- [x] Runnable/verifiable by hand; tests green (ingest tested against a fake Burp MCP server with recorded history fixtures).

## Verified: how the container reaches Burp (2026-12-14)

With Docker Desktop, a server bound to the host's `127.0.0.1:9876` is reachable from the container as `host.docker.internal:9876`, so Burp stays on loopback. Tested with the stand-in server (`backend/tests/fake_burp.py`); it answers 403 unless `Host` is local, and the app gets through.

**Real Burp (extension 1.1.2), same day.** The app's container reports it as connected. A one-item read made with the same MCP library from the host worked: protocol 2025-11-25, plain JSON replies (the stand-in uses SSE), item cut at exactly 5,000 characters with the expected marker. No approval dialog held the call up. Still to try: a full Sync from the UI, and a denial.

## Findings from the official server's source (PortSwigger/mcp-server `main`, v1.1.2, read 2026-12-14)

Read from source, not yet tried against a running Burp.

- The tool is `get_proxy_http_history` (snake_case), arguments `count` and `offset`, both required. Items come back as one text block of JSON objects separated by blank lines; past the end it answers `Reached end of items`.
- **Each item is capped at 5,000 characters of JSON**: longer strings are cut and end in `... (truncated)`. No history tool returns the full message, so "full raw request + response" **cannot be met** with the official server alone.
- An item has only `request`, `response` and `notes`: no id, time, host, port or scheme. The host must be read from the request; the scheme is not known.
- Messages are text, so binary bodies are not byte-exact.
- The server rejects (403) any `Host` other than `localhost` / `127.0.0.1`. With the default `BURP_MCP_URL` (`host.docker.internal`) the client must send `Host: localhost:9876`.
- Approval is a dialog in Burp: the call waits until it is answered. A denial is ordinary text (`HTTP history access denied by Burp Suite`), not an error.

## Decisions (2026-12-14)

- **Official server now, our own extension next (ticket 09).** `app/burp.py` produces `HistoryItem`s; another source only has to produce the same.
- **Syncing again adds only what is missing**, comparing whole messages, so pressing Sync twice does not double the list. Nothing is ever removed, even when Burp starts with an empty history. Smarter dedup stays in ticket 04.
- **Pages of 1,000**: with "Allow Once" Burp asks again for every page.
- **The address is configured with `BURP_MCP_URL`**, not in the UI (settings arrive with ticket 06).
- **Sync imports the whole Burp history**, other targets included, until the filters of ticket 04.
