# 09: Own Burp extension — full messages

**What to build:** A small Burp (Montoya) extension that hands HackBot the proxy history in full, replacing the official MCP server as the source for Sync. The hunter sees complete requests and responses, however long.

**Why:** the official server cuts each item at 5,000 characters and leaves out id, time, port and scheme (see ticket 03). Brought forward from Phase 3 on 2026-12-14.

**Blocked by:** 03

**Status:** needs-triage

- [ ] Byte-exact request and response, with Burp's id, time, host, port and scheme.
- [ ] Incremental: asks only for what came after the last item seen.
- [ ] Read-only, reachable from the local machine only, with consent asked in Burp.
- [ ] Sync uses the extension when present and falls back to the official server, saying which one is in use.
- [ ] Exchanges already stored as incomplete are completed, not duplicated.
- [ ] Build and installation documented; tests green.

## Open questions

- Transport: MCP like the official server, or plain HTTP?
- Does it run before ticket 04 (dedup) or after? Ids and times make incremental sync simpler.
