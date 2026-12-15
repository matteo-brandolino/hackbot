# 04: Deduplication + noise filter + incremental sync

**What to build:** Syncing no longer floods the project. Duplicate requests are collapsed and noise is excluded on ingest, and repeated syncs are incremental (only new traffic). The hunter can tune the noise filter per project.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] Dedup key `(method, host, normalized_path, body_hash)` collapses duplicates into one exchange record with a hit count.
- [ ] Noise filter at ingest: excluded static-asset extensions, excluded/third-party hosts, and out-of-scope hosts (only when the project has a confirmed scope); defaults sensible.
- [ ] Noise filter rules editable per project (add/remove extensions and hosts) via UI.
- [ ] Incremental sync: only traffic new since the last sync is added (last-seen position tracked).
- [ ] Optional "auto-sync every 30s" toggle.
- [ ] UI for the filter settings designed with the `impeccable` skill in the Transit-map world.
- [ ] Runnable/verifiable by hand; tests green (dedup + noise + incremental tested via API seam against fixtures, dedup key tested as a pure function).

## Open question (decide before implementing)

Traffic dropped as out-of-scope is not re-imported by an incremental sync if the scope is widened later, which conflicts with recomputing marks on scope edits. Options: keep out-of-scope exchanges and hide them, or offer a full re-sync.

## Notes from ticket 03

- Sync already skips messages the project has, by comparing them whole. This ticket replaces that with the dedup key.
- A request synced before its response arrived is stored again, with the response, by the next sync. The dedup must merge the two. (Only through the MCP server: the extension of ticket 09 completes it in place.)
- The official server gives no id or time: "last-seen position" can only be an offset, which is meaningless after Burp's history is cleared or another Burp project is opened.
- `body_hash` of a cut message covers only the part received.

## Scope filter at the source (agreed 2026-12-14)

Today a sync imports the whole Burp history, cookies and data of unrelated sites included. Out-of-scope traffic should be left in Burp instead of being stored and hidden.

- [ ] When the project has a confirmed scope, a sync through the HackBot extension does not transfer out-of-scope exchanges. Without a scope (e.g. a practice lab) everything is imported, as now.
- [ ] The sync result says how many were left out, so that nothing disappears silently.
- [ ] After the scope is widened, the next sync brings in what had been left out.

Notes:

- The scope is ours (`app/scope.py`), not Burp's: the extension stays unaware of it. Its `/index` gives only id, time and whether there is a response; it needs host, port, scheme and path too, so that the backend can choose before asking for the items. This changes the protocol: raise `API_VERSION` on both sides.
- The official MCP server cannot filter: there the backend has to discard after receiving.
- To decide: what to do with hosts no rule mentions (neither in nor out), and with out-of-scope exchanges already stored.
- Seen in burp-ai-agent and BurpMCP-Ultra, which filter on Burp's own scope.

## Media bodies are not stored (agreed 2026-12-14)

Everything useful is stored whole, whatever its length: what is too long for an LLM is cut when asking, never when storing (see tickets 06 and 08). Space is saved by dropping bodies nobody will read.

- [ ] Response bodies of images, fonts, audio and video are not stored; headers, media type and body size are. The inspector says the body was left out, and does not call it incomplete.
- [ ] Kept whole: SVG (it can carry scripts), documents and archives, every request body (uploads included), and anything whose content does not match the declared media type (e.g. HTML served as `image/png`).

Notes:

- "Left out" needs its own flag, apart from `response_truncated`.
- The digest must be computed before dropping the body, and the matching in `app/ingest.py` (`_same_exchange`) must not rely on the dropped part. Otherwise the next sync adds the exchange again.
- To decide: whether to drop the bodies already stored.
