# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

delegated: Python + FastAPI backend serving a React + TypeScript + Vite frontend (shadcn/ui + Tailwind), PostgreSQL + Alembic, packaged with docker-compose. Scaffolded from the official `fastapi/full-stack-fastapi-template`, trimmed (no auth). Chosen for mature MCP/LLM libraries and a modern typed frontend; confirmed with the user during planning.

## Users

A single bug bounty hunter (the developer themselves) running authorized testing against targets on the Intigriti platform. They work solo, locally, in long focused recon sessions, driving traffic through Burp Suite. Technical expert; comfortable with IDEs, terminals, and Burp. No other actors — single-user, no accounts.

## Product Purpose

Turn the flat, noisy Burp proxy history into durable understanding of a target application. The app ingests Burp traffic over MCP, reconstructs a navigable map (functional areas → logical endpoints), keeps human + AI notes attached to the exact evidence, and (later phases) visualizes API flows and manages a vulnerability lifecycle. Success: the hunter opens a project and immediately sees what the app is, what's in scope, what they've learned, and where to look next — instead of re-exploring a flat history every session.

## Positioning

A local-first, human-in-the-loop recon console purpose-built around Burp's official MCP server and the hunter's own LLM (local uncensored Ollama by default, optional Regolo "Hard Mode" boost). Unlike generic AI pentest agents, it never sends attack traffic on its own: the AI proposes, the human approves and launches. Data stays on the machine; the map and notes are the accumulating memory of a target.

## Operating Context

Runs on the hunter's machine alongside Burp Suite Professional (MCP server on 127.0.0.1:9876, with Burp's native approval gating) and an Ollama server on the LAN (http://192.168.1.97:11434, model `huihui_ai/Qwen3.8-abliterated:latest`), reachable from containers directly. Used in multi-hour sessions, often two monitors, frequently reading raw HTTP request/response bytes and cross-referencing endpoints. Intigriti program rules and scope are pasted in per project and injected into the AI's system prompt. Reference ecosystem: PortSwigger Burp MCP server, community tools (six2dez/burp-ai-agent, praetor, ptai) studied for ideas, not dependencies.

## Capabilities and Constraints

- Connect to the Burp MCP server as a client; on-demand "Sync" (plus optional auto-sync) of proxy history; incremental, deduplicated, noise-filtered ingest.
- Reconstruct an application map: normalize concrete URLs into logical endpoints (`/user/123` → `/user/{id}`), group into functional areas, with AI-proposed semantic labels the human can override.
- Per-project scope definition; every endpoint flagged in/out-of-scope; visible warnings on out-of-scope material.
- Notes in Markdown attachable at project / functional-area / endpoint / exchange level, with author (human or model) + timestamp; AI notes are distinct "suggestions" promoted or dismissed by the human.
- Full raw request/response retained per exchange and inspectable.
- LLM router over the OpenAI-compatible surface; Phase 1 wires only local Ollama, behind an abstraction ready for Regolo Hard Mode and per-task routing.
- Human-in-the-loop is a hard product principle: the app only ever reads from Burp (gated by Burp) in Phase 1; it never auto-sends attack traffic.
- No authentication, multi-user, remote/cloud hosting, or HTTPS — a purely local single-user tool.
- Must be runnable and testable at every build increment (`docker compose up`), never only at the end.
- Burp Professional available (scanner issues / Collaborator ingestible); the app still works fully on Community, with Pro features additive.

## Brand Commitments

Working name: "Bug Bounty HackBot" (internal; not public-facing). No external branding, logo, or identity constraints. Voice: direct, technical, no fluff — a tool for an expert, not a consumer product.

## Evidence on Hand

No real target data yet (greenfield). Realistic inputs during use: Burp proxy histories ranging from tens to several thousand exchanges per target; endpoints per app from ~10 to a few hundred; functional areas typically 5–20. Raw request/response bodies can be large (KBs to low MBs). No fabricated screenshots, metrics, or testimonials.

## Product Principles

1. **Memory over re-exploration** — the map and notes accumulate understanding across sessions; nothing learned is lost.
2. **Human-in-the-loop, always** — the AI proposes; the human confirms and acts. No autonomous attacks.
3. **Local-first and private** — data stays on the machine; leaving it (Regolo Hard Mode) is an explicit, deliberate act.
4. **Evidence-anchored** — every note, label, and hypothesis points back to the exact request/response that justifies it; guesses stay visibly separate from confirmed facts.
5. **Scope is sacred** — in/out-of-scope is always visible; the tool protects the hunter from breaking program rules.

## Accessibility & Inclusion

Keyboard-first operation expected (power tool, long sessions). Dense dark UI must still meet legible contrast for body and code text; color is never the only carrier of meaning (scope and human/AI distinctions also use labels/icons).
