# 07: Human notes (multi-level, Markdown)

**What to build:** The hunter can attach Markdown notes at every level — project, functional area, endpoint, and individual exchange. Each note shows its author (human) and timestamp. Notes can be edited and deleted. Note panels appear in the right pane of the shell, contextual to what's selected.

**Blocked by:** 05

**Status:** ready-for-agent

- [ ] Attach a Markdown note to a project / functional area / endpoint / exchange.
- [ ] Each note records author (human) + timestamp; rendered Markdown.
- [ ] Create / edit / delete notes.
- [ ] Right-pane notes panel is contextual to the current selection at each level.
- [ ] Model + migration for `note` (polymorphic target: level + id).
- [ ] UI designed with the `impeccable` skill in the Transit-map world (right-pane note cards).
- [ ] Runnable/verifiable by hand; tests green (attach/edit/delete at each level via API seam).
