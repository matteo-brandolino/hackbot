# 09: Own Burp extension — full messages

**What to build:** A small Burp (Montoya) extension that hands HackBot the proxy history in full, replacing the official MCP server as the source for Sync. The hunter sees complete requests and responses, however long.

**Why:** the official server cuts each item at 5,000 characters and leaves out id, time, port and scheme (see ticket 03). Brought forward from Phase 3 on 2026-12-14.

**Blocked by:** 03

**Status:** ready-for-agent

- [x] Byte-exact request and response, with Burp's id, time, host, port and scheme.
- [x] Incremental: asks only for what came after the last item seen.
- [x] Read-only, reachable from the local machine only, with consent asked in Burp.
- [x] Sync uses the extension when present and falls back to the official server, saying which one is in use.
- [x] Exchanges already stored as incomplete are completed, not duplicated.
- [x] Build and installation documented; tests green.

## Decisions (2026-12-14)

- **Plain HTTP, not MCP.** HackBot is the only reader, and needs exact bytes and its own cursor. MCP would add a library and gain nothing.
- **An index first, then only the missing items.** "Everything after the last id" was discarded: it misses responses that arrive later, and breaks when the history is cleared or another Burp project is opened.
- **An item is identified by Burp's id and time together**, because ids start again in each Burp project.
- **The server is hand-written.** Burp's Java runtime has no `jdk.httpserver` module, so the standard one would fail at load time.
- **A denial never falls back to the MCP server.** Only an absent extension does.
- **Matching with what the MCP server brought** compares the ASCII part of the messages, since that server turns bytes into text. Only exchanges still in Burp's history can be completed.
- **Goes before ticket 04**, which can now rely on ids and times.

## Tested

Java tests; the server on Burp's own runtime, reached from the container; the app against it with invented traffic. **Real Burp, 2026-12-15:** loaded by hand, first sync of 121 exchanges, none cut. Not tried with real traffic: completing exchanges the MCP server had cut (covered by tests only).
