# 06: AI semantic labels (local LLM router)

**What to build:** The minimal LLM client from ticket 02 grows into the LLM router (local Ollama, OpenAI-compatible surface), with the project's pasted program rules injected into the system prompt. The AI reads the endpoints and **proposes** semantic functional areas (e.g. "Authentication", "Checkout") and assignments; the hunter accepts, renames, or moves them — the AI never finalizes. Degrades gracefully if the LLM is offline.

**Blocked by:** 05

**Status:** ready-for-agent

- [x] LLM router, built on the ticket 02 client, targets the OpenAI-compatible `/v1/chat/completions` surface; configurable base URL + model (settings), key never hardcoded; abstraction ready for a second provider (Regolo) without reshaping.
- [x] Project program rules, when present, injected into the system prompt for all AI calls on that project.
- [x] AI proposes semantic area names + endpoint assignments as **proposals** (never auto-applied).
- [x] Hunter can accept / rename / move proposed areas and assignments; manual overrides win.
- [x] Graceful degradation when the LLM is unreachable (clear error; map still fully usable).
- [x] Models + migration for `settings` (LLM config).
- [x] UI designed with the `impeccable` skill in the Transit-map world; AI proposals visually distinct from confirmed structure.
- [x] Runnable/verifiable by hand; tests green (AI labeling tested against a fake OpenAI-compatible endpoint with canned responses; offline path tested).

## What is sent to the LLM (agreed 2026-12-14)

The database keeps whole messages; each AI task gets only the part it needs. The local model has a context of 32,768 tokens, shared by instructions, program rules, data and reply.

- [x] Labelling sends method, host, path and parameter names per endpoint: no bodies, no header, cookie or parameter values.
- [x] The router knows the context size of the model and measures the prompt before sending. What does not fit is split into several calls, or refused with a clear error: never cut silently, by us or by Ollama.

## Decisions (2026-12-15, taken while implementing: to be confirmed by the hunter)

- **Proposals are saved, apart from the map** (`endpoint.suggested_area`), so that a reload does not lose an answer that took a minute. A long map takes several calls of at most 100 endpoints, and each is saved as it arrives.
- **Not sent**: what was placed or named by hand, static files, and what is out of scope.
- **Accepting counts as deciding by hand**: the AI never touches it again.
- **An accepted area takes over the automatic one it contains whole**: `/users` becomes "Profile", so that new traffic under `/users` lands there too.
- **The answer is not trusted**: unknown numbers are dropped, an endpoint listed twice goes to the first area, names that differ only in case are one area.
- **Prompt size is estimated, on the high side** (3 bytes per token): no tokenizer is at hand. A quarter of the context is kept for the answer. If Ollama says it runs the model with a smaller context than the one in Settings, the answer is refused.
- **Settings are for the whole app**: address, model, context. `.env` gives the defaults; the API key (`LLM_API_KEY`) is only there, never stored nor shown. Per-task routing is not built: each task already receives its client from one place (`get_llm` in `app/api/deps.py`).

## Tested, and not

Backend tests with a fake model; migration both ways; in Chrome with the real local model (Qwen3.8, 32,768 tokens) and invented traffic: about 50 seconds for 30-40 endpoints, sensible areas, an instruction planted in the program rules ignored. **Not yet on a real map, nor on one long enough for several calls to the real model.**
