# Spec: Phase 1 — Foundation, Burp MCP ingest & app map

Status: ready-for-agent

## Problem Statement

As a bug bounty hunter working on Intigriti, I drive a lot of traffic through Burp Suite while exploring a target application. That traffic accumulates as a long, flat, noisy proxy history: hundreds of requests mixing real application endpoints with CDN assets, analytics and third-party noise, with no structure and no memory. I can't easily see "what is this app, really?" — which endpoints exist, how they group by function (auth, profile, checkout…), which are in or out of program scope, and what I've already learned or suspected about each. My notes live in scattered places (text files, my head, Burp comments) and nothing connects a note to the exact request it's about. I lose context between sessions, re-explore things I already mapped, and have no single, pleasant place to build up an understanding of the target over time.

## Solution

A local web app (runs only on my machine, no data leaves it) that connects to Burp via the official PortSwigger MCP server, pulls the proxy history on demand, filters out the noise, and turns it into a clean, navigable **map of the application**: logical endpoints (with path parameters collapsed), grouped into **functional areas** that an LLM proposes and I can rename and reorganize. Every endpoint is marked in-scope or out-of-scope against the Intigriti program rules I paste in. At every level — project, functional area, endpoint, individual request — both I and the AI can attach **notes** in Markdown; AI notes arrive as clearly-separated suggestions that I promote to confirmed notes with one click. The whole thing is built to be genuinely nice to use (clean UI, curated with the impeccable skill).

Phase 1 delivers the foundation and this read/organize/annotate loop. The API-flow graph, AI vulnerability analysis, the vulnerability lifecycle, and the Hard Mode (Regolo) escalation are deliberately later phases that build on this base.

## User Stories

### Project & scope

1. As a hunter, I want to create a project per target (an Intigriti program or a practice lab such as PortSwigger's), so that each engagement's data, map and notes stay isolated and portable.
2. As a hunter, I want to paste the Intigriti program's rules and scope (in-scope domains/IPs, out-of-scope, testing rules) into a project, so that the app and the AI both know the boundaries. This step is optional; the local AI proposes the patterns and they take effect only after I confirm them.
3. As a hunter, I want the pasted program rules to be injected into the system prompt used for every AI call on that project, so that AI suggestions respect the program's constraints.
4. As a hunter, I want every discovered endpoint automatically marked in-scope or out-of-scope against my confirmed scope (when I defined one), so that I can focus on what I'm allowed to test.
5. As a hunter, I want a clear visual warning when I'm looking at or about to act on out-of-scope material, so that I don't accidentally break program rules.
6. As a hunter, I want to edit the scope later and have in/out-of-scope marks recomputed, so that the map stays correct as my understanding of scope changes.
7. As a hunter, I want a project to live as a self-contained, portable unit, so that I can back it up or move it between machines.

### Burp connection & ingest

8. As a hunter, I want to configure the Burp MCP server endpoint (host/port), so that the app knows where to reach Burp.
9. As a hunter, I want to see the live connection status to the Burp MCP server, so that I know whether ingest will work before I try.
10. As a hunter, I want a "Sync" button that pulls the current Burp proxy history, so that I control exactly when data is imported.
11. As a hunter, I want syncs to be incremental (only new traffic since the last sync), so that repeated syncs are fast and don't duplicate data.
12. As a hunter, I want an optional "auto-sync every N seconds" toggle, so that I can keep the map updating hands-free during an active session.
13. As a hunter, I want duplicate requests collapsed on ingest (same method + host + normalized path + body hash), so that the map isn't flooded with identical calls.
14. As a hunter, I want noise filtered out on ingest (static assets, known third-party/analytics hosts, out-of-scope hosts), so that the map shows the application, not the plumbing.
15. As a hunter, I want to tune the noise filter (add/remove excluded extensions and hosts), so that I can adapt it to each target.
16. As a hunter, I want each ingested exchange to retain its full raw request and response, so that I can inspect the exact bytes later.
17. As a hunter using Burp Professional, I want scanner issues (and later Collaborator data) ingested too when available, so that Burp's own findings are part of the picture — while the app still works fully on Community.
18. As a hunter, I want ingest to respect Burp's native approval gating, so that the app never reads history or sends requests without Burp's consent flow.

### App map

19. As a hunter, I want concrete requests to the same resource collapsed into one logical endpoint with parameterized path segments (e.g. `/user/123` and `/user/456` → `/user/{id}`), so that the map shows structure, not instances.
20. As a hunter, I want logical endpoints grouped into coarse groups by host and path prefix automatically, so that I get a first useful structure for free.
21. As a hunter, I want the AI to propose semantic functional areas (e.g. "Authentication", "Checkout", "Profile") and assign endpoints to them, so that the map reads by purpose, not just by URL.
22. As a hunter, I want to rename, create, delete and move endpoints between functional areas by hand, so that I always have final say over the map.
23. As a hunter, I want to browse the map as a tree/list of functional areas → endpoints, so that I can navigate the target at a glance.
24. As a hunter, I want to open an endpoint and see its methods, representative parameters, and the concrete requests that rolled up into it, so that I can drill from structure down to evidence.
25. As a hunter, I want to inspect the full raw request/response of any concrete exchange under an endpoint, so that I can read exactly what happened.
26. As a hunter, I want the map to persist and accumulate across syncs and sessions, so that my understanding of the target grows rather than resetting.
27. As a hunter, I want my manual map edits preserved across subsequent syncs, so that re-syncing never clobbers my organization work.

### Notes (human + AI)

28. As a hunter, I want to attach Markdown notes at the project, functional-area, endpoint, and individual-request levels, so that I can record insight wherever it belongs.
29. As a hunter, I want each note to show its author (me, or the specific model) and a timestamp, so that I can tell human reasoning from machine suggestion.
30. As a hunter, I want AI-authored notes shown as visually-distinct "suggestions" separate from my confirmed notes, so that I never confuse a guess with something I've verified.
31. As a hunter, I want to promote an AI suggestion to a confirmed note with one click (or dismiss it), so that curating the AI's output is frictionless.
32. As a hunter, I want to edit and delete notes, so that I can keep them accurate.
33. As a hunter, I want to ask the AI to comment on a specific endpoint/request and have its reply land as a suggestion note on that item, so that I can pull analysis into the right context on demand.

### LLM engine (Phase 1 scope: local only)

34. As a hunter, I want all AI features in Phase 1 to run against my local Ollama model by default, so that nothing leaves my machine and it costs nothing.
35. As a hunter, I want the LLM endpoint and model configurable, so that I can point it at my local server without touching code.
36. As a hunter, I want AI calls to degrade gracefully when the LLM is unreachable (clear error, map/notes still usable), so that a down model never blocks my manual work.

### App shell & UX

37. As a hunter, I want to launch the whole app with Docker in one command, so that setup is reproducible and I gain container experience.
38. As a hunter, I want a clean, responsive, pleasant UI, so that long sessions of exploration are comfortable.
39. As a hunter, I want no login/authentication, so that a purely local single-user tool doesn't nag me for credentials.
40. As the developer, I want the app to be runnable and testable at every increment as it grows, so that I can see and exercise each slice working before the next is built, rather than only at the end.

## Implementation Decisions

**Architecture.** Local web app. Python + FastAPI backend that acts as (a) an MCP client of the Burp MCP server, (b) an LLM router, and (c) the ingest/mapping engine. React + TypeScript + Vite frontend. Single user, local only; **no authentication** (no JWT, users, sessions, or password recovery).

**Starting point.** Scaffold from the official `fastapi/full-stack-fastapi-template`, trimmed: remove all auth (routes, models, deps `CurrentUser`, `core/security.py`, superuser seed, email/Mailpit, frontend login/signup/recover routes and the router's login redirect), remove Traefik/HTTPS/Sentry and the production deploy compose. Keep: FastAPI app wiring and CORS, SQLModel setup, Alembic config (`target_metadata = SQLModel.metadata`), the DB session dependency (`get_db`/`SessionDep`), `prestart.sh` running `alembic upgrade head` (minus the superuser seed), the generated-client toolchain, and the Vite/React/TanStack Query/TanStack Router/shadcn-ui/Tailwind frontend shell. The template's `Item` vertical is kept as the pattern to copy for new modules until our modules work, then removed. Regenerate a single fresh initial Alembic migration from the trimmed models.

**Database.** PostgreSQL, in a container. Migrations via Alembic. Structured data (projects, endpoints, functional areas, concrete exchanges' metadata, notes, scope rules, settings) in Postgres; large raw request/response bodies stored as blobs (filesystem or a dedicated blob column/table) referenced from the exchange records.

**Packaging.** docker-compose with two services: `db` (postgres:18) and `backend` (FastAPI serving the built frontend). Ollama runs on a LAN host (default `http://192.168.1.97:11434`, configurable), reachable from containers without special networking. Burp runs on the host and listens on its loopback (our extension on `127.0.0.1:9877`, the official MCP server on `127.0.0.1:9876`); with Docker Desktop the container reaches both as `host.docker.internal`, without exposing Burp on the network.

**Burp integration.** Build on the official PortSwigger Burp MCP server (`127.0.0.1:9876`, Streamable HTTP `/mcp`, with Burp's native approval gating). The backend is an MCP client. Ingest reads via `get_proxy_http_history`, which cuts each item at about 5,000 characters: so our own extension (ticket 09, plain HTTP on `127.0.0.1:9877`) is tried first and supplies them in full, and the MCP server is the fallback (and `GetProxyWebsocketHistory` where relevant). The app map (sitemap) and scope are **not** taken from Burp (the MCP server exposes neither) — the map is reconstructed by us from proxy history, and scope comes from the pasted Intigriti rules. On Burp Professional, additionally ingest `GetScannerIssues`; Collaborator payloads/interactions are available but their use is a later phase. Edition is detected/handled so Pro features are additive, never required.

**Ingest pipeline.** Manual "Sync" is the default; optional auto-sync toggle (default interval 30s). Incremental sync compares Burp's whole index with what is stored and asks only for what is missing. Deduplication key: `(method, host, path with query, body_hash)`; every capture is kept, and repeated ones are listed once (ticket 04). Noise filter at ingest time: configurable excluded extensions (static assets), excluded/third-party hosts, and out-of-scope hosts; filter rules are per-project and editable.

**Map-building pipeline (the algorithmic core).** Three stages, each overridable by the user: (1) **Normalization** — collapse concrete URLs into logical endpoints by parameterizing variable path segments (heuristic: numeric, UUID, and high-cardinality segments become `{param}`), with optional AI confirmation; (2) **Grouping** — coarse groups by host + path prefix; (3) **Semantic labeling** — AI proposes functional areas and assigns endpoints to them. Heuristics run first and deterministically; the AI only *suggests* labels/areas and assignments. All AI output is a proposal the user can accept, rename, or override. Manual map edits are preserved across subsequent syncs (re-sync merges new traffic without clobbering user organization).

**Storing and prompting are separate.** Captured messages are stored whole (media bodies excepted, ticket 04), because what is cut at import is lost once Burp's history is cleared. Each AI task then gets only the part it needs, and the prompt says what was left out (tickets 06 and 08).

**Scope engine.** Scope is optional per project: with no confirmed scope, nothing is marked or filtered as out-of-scope and the UI says no scope is defined. When rules are pasted, the local LLM proposes in-scope / out-of-scope host/path patterns, which take effect only after the hunter confirms them; rules are stored per project. Every endpoint carries a computed in/out-of-scope flag; editing scope recomputes flags. The raw pasted program rules are injected into the system prompt of every AI call for that project.

**LLM router.** A single provider abstraction targeting the OpenAI-compatible `/v1/chat/completions` surface, so providers differ only by `base_url` + API key + model id. A minimal version arrives with ticket 02 (scope extraction) and grows into the router with ticket 06. Phase 1 wires **only** the local Ollama provider (Ollama's OpenAI-compatible endpoint), configurable via settings (URL + model). The abstraction is designed so a second provider (Regolo, Hard Mode) and per-task routing slot in during Phase 2 without reshaping the interface. API keys/config come from env/settings, never hardcoded.

**Backend module layout.** New SQLModel-backed modules following the template's `Item` layering (Base/Create/Update/Public + table model), each with its own router registered in `api/main.py` and its own Alembic migration: `project`, `scope_rule`, `functional_area`, `endpoint`, `exchange` (concrete request/response + blob reference), `note`, `settings`. Relationships use FK + cascade delete (e.g. endpoints belong to a project/area; exchanges belong to an endpoint; notes polymorphically attach to a target by type + id).

**Note model.** A note has: target (level + id: project / functional_area / endpoint / exchange), body (Markdown), author (`human` or a model identifier), timestamp, and a status distinguishing **confirmed** notes from AI **suggestions**. Promoting a suggestion flips its status; dismissing deletes it.

**Frontend.** TanStack Router routes under the (de-authed) layout shell; TanStack Query against the auto-generated typed client (regenerated after backend route changes). Primary views: project list/create, scope editor, map tree (functional areas → endpoints), endpoint detail (methods, params, concrete exchanges, raw req/resp viewer), and notes panels at each level with the human/AI suggestion distinction. UI built to a high bar using the impeccable skill.

## Testing Decisions

**What makes a good test here:** it exercises external, observable behavior, not implementation details. The canonical shape is: given a recorded Burp proxy history and a scope definition, drive the backend through its HTTP API and assert on the resulting map, scope flags, dedup/noise behavior, and notes — with the two external systems faked.

**Primary seam — the backend HTTP API.** Tests drive the real FastAPI app (against a test Postgres) with the two external dependencies injected as fakes:
- **Fake Burp MCP server** returning recorded proxy-history fixtures, so ingest, incremental sync, dedup, and noise filtering are tested deterministically without a live Burp.
- **Fake OpenAI-compatible LLM endpoint** returning canned completions, so semantic labeling/grouping and AI note suggestions are deterministic and offline.
This is the single integration seam; the external services are the only things stubbed, following the template's `tests/` convention (a test DB, `conftest.py` fixtures, route tests under `tests/api/routes/`).

**Secondary seam — the map-building pipeline as pure functions.** Path normalization (`/user/123` + `/user/456` → `/user/{id}`), coarse grouping, and the dedup key are pure logic and get focused unit tests directly (table-driven: input exchanges → expected logical endpoints/groups), because this is the algorithmic core and deserves tests beyond what the API seam gives.

**Modules tested:** ingest (sync/incremental/dedup/noise), map pipeline (normalization/grouping), scope engine (pattern extraction with confirmation, the no-scope case, in/out-of-scope computation + recompute on edit), notes (attach at each level, author/status, promote/dismiss), and the LLM router against the fake endpoint (including graceful degradation when the LLM is unreachable).

**Prior art:** the trimmed template's own route tests and `conftest.py` DB fixtures are the model to follow for API-seam tests.

**Incremental, runnable-at-each-step delivery.** The developer wants to test the app by hand as it grows, not only at the end. Implementation is sliced into vertical increments that each leave the app launchable (`docker compose up`) and exercisable: e.g. (1) scaffold trimmed + DB + empty app boots; (2) project create + optional AI-assisted scope; (3) Burp MCP connection + raw ingest with the request/response viewer; (4) dedup + noise filter; (5) normalization + coarse grouping map; (6) AI semantic labeling; (7) notes (human) at each level; (8) AI suggestion notes + promote/dismiss. Each increment ships with its tests green and is manually verifiable in the UI before the next begins. This increment list is the expected build order, not a rigid contract.

## Out of Scope

- **API-flow graph visualization** (React Flow: nodes = endpoints, edges = sequence) — Phase 2.
- **AI vulnerability analysis and the vulnerability lifecycle** (hypothesis → testing → confirmed → reported → dismissed, confidence, class, linked evidence) — Phase 2.
- **Hard Mode / Regolo provider and per-task provider routing**, including keeping exploit/payload generation on the local abliterated model — Phase 2. Phase 1 wires only local Ollama, but behind an abstraction ready for it.
- **Exploit/PoC/payload generation and any sending of attack requests** to the target (always human-approved when it arrives) — later phase.
- **Custom Burp Montoya extension** (fallback only if a needed datum isn't exposed by the official MCP server) — Phase 3.
- **Automatic scope import from the Intigriti API** (Phase 1 uses pasted rules) — Phase 3.
- **Collaborator/OOB workflows** — later phase (data is reachable on Pro, but unused in Phase 1).
- Authentication, multi-user, remote/cloud hosting, HTTPS — explicitly never for this local tool.

## Further Notes

- The broader product vision: an end-to-end bug-bounty hackbot that reads Burp traffic, maps the app, reasons about vulnerabilities, helps craft and (with human approval) launch PoCs, and writes Intigriti reports — all local-first, human-in-the-loop, with an optional Regolo "Hard Mode" boost. Phase 1 is the foundation that everything else builds on.
- **Human-in-the-loop is a product principle**, not just a Phase 2 concern: even in Phase 1, the app only ever *reads* from Burp (gated by Burp's own approval), never sends attack traffic.
- A design note on the LLM split (for Phase 2 context): the local model is an *abliterated* (uncensored) model chosen precisely because safety-tuned hosted models may refuse offensive-security content; this is why exploit generation is planned to stay local even once Regolo is wired.
- Reference material gathered during planning (do not treat as committed deps): official Burp MCP server `github.com/PortSwigger/mcp-server`; richer community alternative `six2dez/burp-ai-agent`; `praetor` for engagement-graph/evidence-store ideas; `ptai` for the "proven findings vs guesses" separation that informs the notes suggestion/confirmed split; Regolo is OpenAI-compatible at `https://api.regolo.ai/v1` with a runtime model catalog at `GET /models`.
- The trimmed template clone used for study lives in the session scratchpad and is disposable; the real scaffold is created fresh in this repo.
