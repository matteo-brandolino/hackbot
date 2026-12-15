# 06: AI semantic labels (local LLM router)

**What to build:** The minimal LLM client from ticket 02 grows into the LLM router (local Ollama, OpenAI-compatible surface), with the project's pasted program rules injected into the system prompt. The AI reads the endpoints and **proposes** semantic functional areas (e.g. "Authentication", "Checkout") and assignments; the hunter accepts, renames, or moves them — the AI never finalizes. Degrades gracefully if the LLM is offline.

**Blocked by:** 05

**Status:** ready-for-agent

- [ ] LLM router, built on the ticket 02 client, targets the OpenAI-compatible `/v1/chat/completions` surface; configurable base URL + model (settings), key never hardcoded; abstraction ready for a second provider (Regolo) without reshaping.
- [ ] Project program rules, when present, injected into the system prompt for all AI calls on that project.
- [ ] AI proposes semantic area names + endpoint assignments as **proposals** (never auto-applied).
- [ ] Hunter can accept / rename / move proposed areas and assignments; manual overrides win.
- [ ] Graceful degradation when the LLM is unreachable (clear error; map still fully usable).
- [ ] Models + migration for `settings` (LLM config).
- [ ] UI designed with the `impeccable` skill in the Transit-map world; AI proposals visually distinct from confirmed structure.
- [ ] Runnable/verifiable by hand; tests green (AI labeling tested against a fake OpenAI-compatible endpoint with canned responses; offline path tested).

## What is sent to the LLM (agreed 2026-12-14)

The database keeps whole messages; each AI task gets only the part it needs. The local model has a context of 32,768 tokens, shared by instructions, program rules, data and reply.

- [ ] Labelling sends method, host, path and parameter names per endpoint: no bodies, no header, cookie or parameter values.
- [ ] The router knows the context size of the model and measures the prompt before sending. What does not fit is split into several calls, or refused with a clear error: never cut silently, by us or by Ollama.
