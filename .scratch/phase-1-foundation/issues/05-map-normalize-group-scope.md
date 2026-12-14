# 05: App map — normalization + grouping + scope flags

**What to build:** Cleaned exchanges become a navigable map. Concrete URLs collapse into logical endpoints with parameterized paths; endpoints are grouped (coarse, by host + path prefix) into functional areas shown as the left-rail "transit lines"; every endpoint is flagged in/out-of-scope against the project scope. Opening an endpoint shows its methods, representative params, and the concrete exchanges that rolled up into it (drilling to the raw viewer from ticket 03). Manual map edits (rename/move/create/delete areas and endpoints) are preserved across subsequent syncs.

**Blocked by:** 04

**Status:** ready-for-agent

- [ ] Normalization collapses concrete URLs into logical endpoints (`/user/123` → `/user/{id}`): numeric, UUID, and high-cardinality segments parameterized.
- [ ] Coarse grouping into functional areas by host + path prefix; areas render as left-rail lines, endpoints as stops.
- [ ] Each endpoint flagged in/out-of-scope using the confirmed scope (ticket 02); editing it recomputes flags; out-of-scope visibly marked (label + colour). With no confirmed scope, endpoints carry no mark.
- [ ] Endpoint detail: methods, representative params, rolled-up concrete exchanges, drill to raw req/resp.
- [ ] Manual edits (rename/move/create/delete) preserved across re-sync (merge, never clobber).
- [ ] Models + migrations for `functional_area` and `endpoint`.
- [ ] UI designed with the `impeccable` skill in the Transit-map world (lines/stops + route-strip signature in the inspector header).
- [ ] Runnable/verifiable by hand; tests green (normalization + grouping as pure functions; scope flagging via API seam). Possible future split (05a map / 05b scope flags) if the slice proves too large.
