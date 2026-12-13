# 03: Burp MCP connection + raw ingest + request/response viewer

**What to build:** The hunter configures the Burp MCP server endpoint, sees live connection status, and presses **Sync** to pull the current Burp proxy history into the open project as raw exchanges. They can open any exchange and read its full raw request and response in the center inspector pane. (No dedup/noise/map yet — raw list only.)

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] Backend is an MCP client of the official PortSwigger Burp MCP server (streamable HTTP, configurable host/port); respects Burp's native approval gating.
- [ ] Connection status shown in UI (connected / unreachable / awaiting approval).
- [ ] **Sync** button calls `GetProxyHttpHistory`; exchanges stored in the project with full raw request + response (bodies as blobs referenced from the record).
- [ ] Center inspector renders raw request and response for a selected exchange.
- [ ] Models + migration for `exchange` (+ blob storage).
- [ ] Graceful error if Burp MCP is unreachable (clear message, app still usable).
- [ ] UI designed with the `impeccable` skill in the Transit-map world (inspector-centric center pane).
- [ ] Runnable/verifiable by hand; tests green (ingest tested against a fake Burp MCP server with recorded history fixtures).
