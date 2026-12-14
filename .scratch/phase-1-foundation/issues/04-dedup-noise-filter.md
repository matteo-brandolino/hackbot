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
