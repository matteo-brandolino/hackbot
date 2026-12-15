# 05: App map — normalization + grouping + scope flags

**What to build:** Cleaned exchanges become a navigable map. Concrete URLs collapse into logical endpoints with parameterized paths; endpoints are grouped (coarse, by host + path prefix) into functional areas shown as the left-rail "transit lines"; every endpoint is flagged in/out-of-scope against the project scope. Opening an endpoint shows its methods, representative params, and the concrete exchanges that rolled up into it (drilling to the raw viewer from ticket 03). Manual map edits (rename/move/create/delete areas and endpoints) are preserved across subsequent syncs.

**Blocked by:** 04

**Status:** ready-for-agent

- [x] Normalization collapses concrete URLs into logical endpoints (`/user/123` → `/user/{id}`): numeric, UUID, and high-cardinality segments parameterized.
- [x] Coarse grouping into functional areas by host + path prefix; areas render as left-rail lines, endpoints as stops.
- [x] Each endpoint flagged in/out-of-scope using the confirmed scope (ticket 02); editing it recomputes flags; out-of-scope visibly marked (label + colour). With no confirmed scope, endpoints carry no mark.
- [x] Endpoint detail: methods, representative params, rolled-up concrete exchanges, drill to raw req/resp.
- [x] Manual edits (rename/move/create/delete) preserved across re-sync (merge, never clobber).
- [x] Models + migrations for `functional_area` and `endpoint`.
- [x] UI designed with the `impeccable` skill in the Transit-map world (lines/stops + route-strip signature in the inspector header).
- [x] Runnable/verifiable by hand; tests green (normalization + grouping as pure functions; scope flagging via API seam). Possible future split (05a map / 05b scope flags) if the slice proves too large.

## Decisions (2026-12-15, taken while implementing: to be confirmed by the hunter)

- **In doubt a segment is not collapsed.** An endpoint swallowed by a placeholder is one the hunter never sees; one too many is only clutter. Collapsed by shape: numbers, UUIDs, dates, emails, long hex, tokens, `order-10293`, build hashes in file names. Collapsed by number: 8 or more siblings that look like slugs (a digit, or two separators). Plain words never are, however many: `/api/` with 30 resources is not a parameter. So `/user/alice` and `/user/bob` stay apart until the hunter edits the path.
- **Editing a path is how the hunter corrects the map**: `/user/alice` → `/user/{name}` takes in every request that matches, past and future. The more precise path wins (`/user/me` over `/user/{name}`).
- **One endpoint holds all the methods** of a host and path.
- **The map is recomputed** after each sync, scope or filter change, and when the app starts. Only what was decided by hand is remembered: paths, areas chosen, names, removals.
- **Removing or deleting loses no request**: a removed endpoint can be restored, the endpoints of a deleted area go to "No area".
- **Out-of-scope requests already stored are on the map, marked**; noise is not. The mark comes from the real requests, so an endpoint can be partly in scope.
- **Areas**: host and first telling segment (`api`, `v1`, `en-US` are skipped), when at least two endpoints share it. The rest goes under the host.

- **Static files are apart** (agreed 2026-12-15): one area per host, last and folded. Only files read with GET, without parameters except a version (`?v=3`), and not answering with a page or data. `/js/geolocate.js?callback=f` stays among the endpoints: it takes input.
- **Long hosts are shortened in the middle**, the whole name is in the tooltip.

For later tickets: an endpoint can be merged into another by a sync (06 and 07 must move labels and notes with it: see `_assign_traffic` in `app/app_map.py`); the AI must not move endpoints with `placed` or rename areas with `edited`.

## Tested, and not

Backend tests; migration both ways; the UI in Chrome with invented traffic. Opened by the hunter on two practice labs (2026-12-15), which led to the static files area.
