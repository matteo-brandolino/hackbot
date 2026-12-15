# Bug Bounty HackBot

Local web app that ingests Burp Suite traffic over MCP, builds a navigable map of the target application, lets human and AI annotate findings, visualizes API call flows, and manages a vulnerability lifecycle — with the human approving every offensive action. For bug bounty on Intigriti.

## Where things live (source of truth is files, not chat)

Project state and decisions are tracked in local files, never assumed from conversation context. Before acting, read:

- `PRODUCT.md` — durable product truth (users, purpose, principles, stack).
- `.scratch/phase-1-foundation/spec.md` — the Phase 1 spec (problem, user stories, implementation & testing decisions, out-of-scope).
- `.scratch/phase-1-foundation/issues/01..09-*.md` — the Phase 1 tickets (vertical slices, with blockers).
- `docs/agents/*.md` — issue tracker, triage labels, and domain-doc conventions.
- `.impeccable/mocks/decision/model-pick.html` — the confirmed UI composition reference ("Transit map" dark world).
- This file (`CLAUDE.md`) — conventions and the roadmap below.

When a decision is made, record it in the relevant file before moving on; do not leave it only in the conversation.

## Roadmap (phases)

**Phase 1 — Foundation (speced + ticketed).** Scaffold (trimmed template + Docker + Postgres) → projects + pasted scope → Burp MCP connection + raw ingest + request/response viewer → dedup + noise filter → app map (normalize + group + scope flags) → AI semantic labels (local LLM router) → human notes → AI suggestion notes (promote/dismiss). See the spec and tickets above. Local Ollama only; human-in-the-loop (read-only from Burp).

**Phase 2 — Analysis & flows (not yet speced).**
- API-flow graph with **React Flow**, styled as a transit diagram (nodes = endpoints/stops, edges = sequence/dependency), grouped by functional area.
- **Chat over chosen calls** (asked for by the hunter, 2026-12-15; to be speced later). A chat inside a project where the hunter decides which captured calls are in the context of the session, adds or removes them along the way, and the AI reads them together to cross them (e.g. the same request made by two users, or an id that one response gives and another request accepts).
  - Implied by the local model: room is limited (about 70 KB of calls and conversation with 32,768 tokens), so show how full the context is and never cut silently.
  - Proposed, not decided: answers cite the calls they rely on; the AI may propose a call to add but not read it on its own; a saved answer becomes a confirmed note; cookies and tokens are sent as they are while the model is local; plain code points out values shared between calls; the chat is read-only.
- AI vulnerability analysis + **vulnerability lifecycle** (hypothesis → testing → confirmed → reported → dismissed; confidence; class; linked evidence).
- **Hard Mode / Regolo** provider + per-task LLM routing — reasoning & report-writing go to Regolo; **exploit/payload generation stays on the local abliterated model** (safety-tuned models may refuse).
- Human-approved PoC/payload preparation (no auto-sending of attack traffic).

**Phase 3 — Deepening (not yet speced).**
- Custom Burp **Montoya extension** — brought forward to Phase 1 (ticket 09, `burp-extension/`): the official MCP server cuts messages at about 5,000 characters.
- Automatic **scope import from the Intigriti API** (Phase 1 uses pasted rules).
- **Collaborator / OOB** workflows (data reachable on Burp Pro).

Ticket each phase one at a time (`/to-spec` then `/to-tickets`): Phase 2's spec will be far more accurate after Phase 1 is built and used.

## Development conventions

- **Runnable, testable at every increment.** Build the app in vertical slices: each increment must leave the app launchable (`docker compose up`) and exercisable in the UI, with its tests green, before the next slice starts. The developer tests the app by hand as it grows — never defer all verification to the end. This applies to every implementation task, not just one spec.
- **Design every UI with the `impeccable` skill.** Any task that builds or changes UI must invoke the `impeccable` skill and meet its quality bar — no generic, default, or banal layouts. This is a hard requirement on every UI-bearing ticket, not an afterthought.

## Agent skills

### Issue tracker

Issues and specs live as markdown files under `.scratch/<feature-slug>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles, with default label strings, recorded as `Status:` lines in each issue file. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
