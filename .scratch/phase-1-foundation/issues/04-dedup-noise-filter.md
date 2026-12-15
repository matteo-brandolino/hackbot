# 04: Deduplication + noise filter + incremental sync

**What to build:** Syncing no longer floods the project. Duplicate requests are collapsed and noise is excluded on ingest, and repeated syncs are incremental (only new traffic). The hunter can tune the noise filter per project.

**Blocked by:** 03

**Status:** ready-for-agent

- [x] Dedup key `(method, host, path with query, body_hash)`: duplicates are listed once with a hit count (see Decisions).
- [x] Noise filter at ingest: excluded static-asset extensions, excluded/third-party hosts, and out-of-scope hosts (only when the project has a confirmed scope); defaults sensible.
- [x] Noise filter rules editable per project (add/remove extensions and hosts) via UI.
- [x] Incremental sync: only traffic new since the last sync is added (last-seen position tracked).
- [x] Optional "auto-sync every 30s" toggle.
- [x] UI for the filter settings designed with the `impeccable` skill in the Transit-map world.
- [x] Runnable/verifiable by hand; tests green (dedup + noise + incremental tested via API seam against fixtures, dedup key tested as a pure function).

## Notes from ticket 03

- Sync already skips messages the project has, by comparing them whole. This ticket replaces that with the dedup key.
- A request synced before its response arrived is stored again, with the response, by the next sync. The dedup must merge the two. (Only through the MCP server: the extension of ticket 09 completes it in place.)
- The official server gives no id or time: "last-seen position" can only be an offset, which is meaningless after Burp's history is cleared or another Burp project is opened.
- `body_hash` of a cut message covers only the part received.

## Scope filter at the source (agreed 2026-12-14)

Today a sync imports the whole Burp history, cookies and data of unrelated sites included. Out-of-scope traffic should be left in Burp instead of being stored and hidden.

- [x] When the project has a confirmed scope, a sync through the HackBot extension does not transfer out-of-scope exchanges. Without a scope (e.g. a practice lab) everything is imported, as now.
- [x] The sync result says how many were left out, so that nothing disappears silently.
- [x] After the scope is widened, the next sync brings in what had been left out.

Notes:

- The scope is ours (`app/scope.py`), not Burp's: the extension stays unaware of it. Its `/index` gives only id, time and whether there is a response; it needs host, port, scheme and path too, so that the backend can choose before asking for the items. This changes the protocol: raise `API_VERSION` on both sides.
- The official MCP server cannot filter: there the backend has to discard after receiving.
- Seen in burp-ai-agent and BurpMCP-Ultra, which filter on Burp's own scope.

## Media bodies are not stored (agreed 2026-12-14)

Everything useful is stored whole, whatever its length: what is too long for an LLM is cut when asking, never when storing (see tickets 06 and 08). Space is saved by dropping bodies nobody will read.

- [x] Response bodies of images, fonts, audio and video are not stored; headers, media type and body size are. The inspector says the body was left out, and does not call it incomplete.
- [x] Kept whole: SVG (it can carry scripts), documents and archives, every request body (uploads included), and anything whose content does not match the declared media type (e.g. HTML served as `image/png`).

Notes:

- "Left out" needs its own flag, apart from `response_truncated`.
- The digest must be computed before dropping the body, and the matching in `app/ingest.py` (`_same_exchange`) must not rely on the dropped part. Otherwise the next sync adds the exchange again.

## Decisions (2026-12-15, taken while implementing: to be confirmed by the hunter)

- **Duplicates are grouped, not deleted.** Every capture is stored; the list shows the latest with its count, and the inspector links the others. The same request can answer 200 and then 401, and that difference is often the finding.
- **The query is part of the key**: `?id=1` and `?id=2` are two requests. Collapsing path parameters belongs to ticket 05.
- **Hosts no rule mentions are out of scope**, as `app/scope.py` already says: left in Burp and counted.
- **What is already stored is hidden, never deleted**, when the scope or the filter excludes it, and shown again when they change. "N hidden" in the list opens it.
- **What was left in Burp comes with the next sync** after the rules are widened, if Burp still has it: there is no last-seen position, the index is compared whole each time.
- **Static extensions apply only to GET and HEAD, and not when the response is HTML, JSON or XML**: `/account/x.css` answering with a page can be web cache deception. JavaScript, source maps and SVG are not noise by default.
- **The scope wins over the host list** (agreed 2026-12-15): a host the confirmed scope names at least as precisely as the filter is never noise. `*.mixpanel.com` in scope beats `mixpanel.com` in the filter; `*.shop.com` in scope does not beat `cdn.shop.com`.
- **The default hosts are a short list written by hand**, well-known trackers, fonts and browser services, not taken from a published list and not complete. Public lists have thousands of entries: too many to review, and more likely to hide something useful.
- **Media bodies already stored stay.** Only new ones are left out.
- **Auto-sync** is off at every page load, is silent, and turns itself off at the first error, so that Burp does not ask again every 30 seconds.

## Tested, and not

Backend and Java tests; migration with existing rows; the UI in Chrome with the real Java server and invented traffic. **Not yet: the new extension (protocol 2) in the real Burp.** It must be reloaded there, or HackBot reports a different version.
