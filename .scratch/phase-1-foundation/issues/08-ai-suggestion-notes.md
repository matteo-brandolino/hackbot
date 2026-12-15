# 08: AI suggestion notes + promote/dismiss

**What to build:** The hunter can ask the AI to comment on a specific endpoint or exchange; the reply lands as a **suggestion** note on that item, visually distinct from confirmed human notes. The hunter promotes a suggestion to a confirmed note with one click, or dismisses it. This closes the human + AI notes loop.

**Blocked by:** 06, 07

**Status:** ready-for-agent

- [x] "Ask AI about this" action on an endpoint / exchange; reply stored as a note authored by the model (with timestamp), status = suggestion.
- [x] AI suggestions rendered visually distinct from confirmed notes (dashed/separate treatment; label + icon, not colour alone).
- [x] Promote a suggestion to a confirmed note with one click; dismiss deletes it.
- [x] AI calls reuse the LLM router (ticket 06), program rules in the system prompt; graceful degradation when offline.
- [x] Extends the `note` model with author=model + suggestion/confirmed status.
- [x] UI designed with the `impeccable` skill in the Transit-map world; the promote moment is the focal interaction.
- [x] Runnable/verifiable by hand; tests green (suggestion → promote/dismiss via API seam; AI replies via the fake LLM endpoint).

## What is sent to the LLM (agreed 2026-12-14)

Same principle as ticket 06: whole messages in the database, a reduced version in the prompt.

- [x] The prompt carries the request, the response headers and a reduced response body. Reducing follows the content: JSON keeps its structure and the first items of long lists; HTML keeps forms, links and scripts; other text keeps its beginning and end.
- [x] Whatever is left out is stated in the prompt (what and how much), so the model does not take the excerpt for the whole.
- [x] The hunter can see that the AI read an excerpt, next to the suggestion.
- [x] Reducing is plain code, with its own tests: no LLM call.

Notes:

- An excerpt can hide what matters, such as a single admin in a list of users. Letting the hunter choose the part to send is worth considering here.
- Captured traffic is untrusted: a response can contain instructions aimed at the model. It goes in the prompt as data, as ticket 02 does with the program rules.

## Decisions (2026-12-15, taken while implementing: to be confirmed by the hunter)

- **A question is optional.** When there is one, it is quoted at the top of the answer, and the answer is in its language.
- **For an endpoint, the AI reads** its address, its parameters with some values, and the latest capture of up to three methods. For a request, that capture alone.
- **What fits is sent whole**, cookies and tokens included: the reduced version is only for messages that do not fit. With 32,768 tokens that is about 70 KB in all. Header lines over 600 characters are always shortened.
- **The author stays the model** after a suggestion is confirmed, with "confirmed by you" next to it. What the AI did not see stays written there too. A suggestion is confirmed before it can be edited.
- **Suggestions are counted apart** on the map and in the lists, in amber, so that an answer that arrives while the hunter is elsewhere is easy to find.
- **No Stop button**: the hunter can leave, and the answer waits on the endpoint. Closing the page does not stop the model.
- **Traffic is fenced in the prompt** by tags with a random part, which it cannot close.
- **Not done**: letting the hunter choose which part of a long message to send.

## Tested, and not

Backend tests with a fake model, and of the reducing on its own; migration both ways; in Chrome with the real local model and invented traffic: 20 to 70 seconds per answer, useful comments, and an instruction planted in an HTML comment ignored (one trial: no guarantee). In one answer the model described the end of a list that it had not seen: suggestions do need checking. **Not yet on real traffic.**
