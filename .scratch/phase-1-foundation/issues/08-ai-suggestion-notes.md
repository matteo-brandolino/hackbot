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

## What is sent to the LLM (agreed 2026-12-14)

Same principle as ticket 06: whole messages in the database, a reduced version in the prompt.

- [ ] The prompt carries the request, the response headers and a reduced response body. Reducing follows the content: JSON keeps its structure and the first items of long lists; HTML keeps forms, links and scripts; other text keeps its beginning and end.
- [ ] Whatever is left out is stated in the prompt (what and how much), so the model does not take the excerpt for the whole.
- [ ] The hunter can see that the AI read an excerpt, next to the suggestion.
- [ ] Reducing is plain code, with its own tests: no LLM call.

Notes:

- An excerpt can hide what matters, such as a single admin in a list of users. Letting the hunter choose the part to send is worth considering here.
- Captured traffic is untrusted: a response can contain instructions aimed at the model. It goes in the prompt as data, as ticket 02 does with the program rules.
