# 02: Projects + paste scope

**What to build:** The hunter can create, list, open and delete a project (one per Intigriti target). Inside a project they paste the Intigriti program rules/scope; the text is stored and parsed into in-scope / out-of-scope host & path patterns. A project is a self-contained unit. The scope editor and project switcher live in the shell (project switcher in the header, scope status indicator as "fare zone" chip).

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] Create / list / open / delete projects via API + UI; empty state when no projects.
- [ ] Per-project scope: paste raw program rules; parsed into in/out-of-scope host & path patterns; editable later.
- [ ] Raw pasted rules stored so they can later be injected into the AI system prompt (used in ticket 06).
- [ ] Project switcher in header + scope status chip visible in the shell.
- [ ] Models + migration for `project` and `scope_rule` (SQLModel layering like the template `Item`).
- [ ] UI designed with the `impeccable` skill in the Transit-map world; scope status uses label+icon, not colour alone.
- [ ] Runnable/verifiable by hand; tests green.
