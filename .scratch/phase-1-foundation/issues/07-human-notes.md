# 07: Human notes (multi-level, Markdown)

**What to build:** The hunter can attach Markdown notes at every level — project, functional area, endpoint, and individual exchange. Each note shows its author (human) and timestamp. Notes can be edited and deleted. Note panels appear in the right pane of the shell, contextual to what's selected.

**Blocked by:** 05

**Status:** ready-for-agent

- [x] Attach a Markdown note to a project / functional area / endpoint / exchange.
- [x] Each note records author (human) + timestamp; rendered Markdown.
- [x] Create / edit / delete notes.
- [x] Right-pane notes panel is contextual to the current selection at each level.
- [x] Model + migration for `note` (polymorphic target: level + id).
- [x] UI designed with the `impeccable` skill in the Transit-map world (right-pane note cards).
- [x] Runnable/verifiable by hand; tests green (attach/edit/delete at each level via API seam).

## Decisions (2026-12-15, taken while implementing: to be confirmed by the hunter)

- **The right pane follows the selection**: project, area, endpoint or request. Under the notes of what is selected, it also lists those on what it contains, with a link to each.
- **Areas got a page of their own** (`/areas/{id}`, from the note icon next to the name): until now an area could not be selected.
- **Notes follow what they are about.** When endpoints merge, in a sync or because a path was written by hand, their notes go to the one that remains. Endpoints and areas with notes are not removed by a sync. Notes of a deleted area move to the project and say where they come from.
- **Captures of one request share their notes**: the note stays on the capture it was written on, and the others show it too.
- **Markdown is shown safely**: HTML in a note is shown as text, `javascript:` links are dropped, and images become links, because showing one would call the server of the target.
- **Unsaved text is kept in the browser tab** (`sessionStorage`) until it is saved or cancelled.
- **`note.author`** is "human", or the name of a model from ticket 08.
- A note has no foreign key to its target, because there are four kinds: code that removes areas, endpoints or exchanges has to move or delete their notes (`app/notes.py`).

## Tested, and not

Backend tests at each level; migration both ways; in Chrome with invented traffic, at 1440, 1000 and 390 pixels. **Not yet on a real project.**
