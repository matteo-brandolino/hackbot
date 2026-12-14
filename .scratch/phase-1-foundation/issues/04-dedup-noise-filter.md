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
- A request synced before its response arrived is stored again, with the response, by the next sync. The dedup must merge the two.
- The official server gives no id or time: "last-seen position" can only be an offset, which is meaningless after Burp's history is cleared or another Burp project is opened.
- `body_hash` of a cut message covers only the part received.
