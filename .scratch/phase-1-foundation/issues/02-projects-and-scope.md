# 02: Projects + optional AI-assisted scope

**What to build:** The hunter can create, list, open and delete a project (an Intigriti target, or a practice lab). Scope is optional. When the hunter pastes the program rules, the local LLM proposes in-scope / out-of-scope host & path patterns; the hunter reviews them and only confirmed patterns take effect. A project is a self-contained unit. The scope editor and project switcher live in the shell (project switcher in the header, scope status indicator as "fare zone" chip).

**Blocked by:** 01

**Status:** ready-for-agent

## Projects

- [x] Create / list / open / delete projects via API + UI; empty state when no projects.
- [x] A project works fully without any scope (e.g. PortSwigger labs); nothing forces the scope step.
- [x] Models + migration for `project` and `scope_rule` (SQLModel layering like the template `Item`).
- [x] Remove the template `Item` vertical (model, routes, tests, `crud.py` helper, table migration) once `project` replaces it as the pattern.

## Scope

- [x] Paste raw program rules; the raw text is stored as is (injected into the AI system prompt from ticket 06 on).
- [x] "Extract" asks the local LLM for patterns, each classified in-scope, out-of-scope or unclassified.
- [x] A proposed pattern that does not appear in the pasted text is flagged "check this" (the model must not invent hosts).
- [x] The hunter can edit, reclassify, add and delete patterns, then confirm. Nothing takes effect before confirmation; re-extracting never overwrites the confirmed scope until confirmed again.
- [x] Patterns can also be entered by hand, and the project stays usable when the LLM is unreachable (clear error).
- [x] Matching with a confirmed scope: exclusions beat inclusions; unlisted and unclassified targets are not in scope; a path pattern without a host applies to every in-scope host. Confirming needs at least one in-scope pattern.
- [x] The confirmed scope is editable later.

## LLM client (minimal)

- [x] OpenAI-compatible `/v1/chat/completions` client using `LLM_BASE_URL` / `LLM_MODEL` from the environment, shaped so ticket 06 extends it (settings, second provider) without reshaping.

## UI and verification

- [x] Project switcher in header + scope status chip visible in the shell. With no confirmed scope the chip says no scope is defined, so it never reads as "in scope".
- [x] UI designed with the `impeccable` skill in the Transit-map world; scope status uses label+icon, not colour alone.
- [x] Runnable/verifiable by hand; tests green (fake OpenAI-compatible endpoint; offline path and matching rules tested).

## Decisions (2026-12-14)

- **AI extraction first, human has the last word.**
- **Scope is optional.** With no confirmed scope, nothing is marked or filtered as out-of-scope.
- **Only confirmed patterns are stored.** Proposals live in the open editor; leaving it with unconfirmed changes asks first. The pasted text is saved when extraction starts.
- **Doubtful proposals are never in scope by default.** A pattern that is invalid, or not written in the text, arrives as unclassified if the AI called it in-scope.
- **Re-extracting adds, never overwrites.** Rows already listed keep their classification; a disagreement with the AI becomes a "check this".
- **`*.example.com` does not cover `example.com`.** Confirming needs an in-scope *host* (a path alone would match nothing).
- **Added: "Check a URL"** on the project page, to verify the matching rules by hand before there is traffic.
- **Placeholder content removed** from the shell (fake lines, request, notes, Sync button). Their CSS stays in `shell.css`; the markup is in git (`Shell.tsx` before this ticket) for tickets 03, 05 and 07.
