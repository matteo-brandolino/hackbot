# 08: AI suggestion notes + promote/dismiss

**What to build:** The hunter can ask the AI to comment on a specific endpoint or exchange; the reply lands as a **suggestion** note on that item, visually distinct from confirmed human notes. The hunter promotes a suggestion to a confirmed note with one click, or dismisses it. This closes the human + AI notes loop.

**Blocked by:** 06, 07

**Status:** ready-for-agent

- [ ] "Ask AI about this" action on an endpoint / exchange; reply stored as a note authored by the model (with timestamp), status = suggestion.
- [ ] AI suggestions rendered visually distinct from confirmed notes (dashed/separate treatment; label + icon, not colour alone).
- [ ] Promote a suggestion to a confirmed note with one click; dismiss deletes it.
- [ ] AI calls reuse the LLM router (ticket 06), program rules in the system prompt; graceful degradation when offline.
- [ ] Extends the `note` model with author=model + suggestion/confirmed status.
- [ ] UI designed with the `impeccable` skill in the Transit-map world; the promote moment is the focal interaction.
- [ ] Runnable/verifiable by hand; tests green (suggestion → promote/dismiss via API seam; AI replies via the fake LLM endpoint).
