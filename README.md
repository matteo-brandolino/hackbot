# Bug Bounty HackBot ("Interchange")

A local, single-user recon console for bug bounty on Intigriti. It ingests Burp
Suite traffic over the official PortSwigger MCP server, reconstructs a navigable
**map of the target application** (functional areas → logical endpoints), and
keeps human + AI notes attached to the exact evidence — all local-first and
human-in-the-loop. See `PRODUCT.md` and `.scratch/phase-1-foundation/spec.md`.

**Phase 1, up to ticket 02**: create projects and, optionally, give each one a
scope. Paste the program rules, let the local AI propose host and path patterns,
correct them and confirm: only confirmed patterns take effect. Without a scope
(e.g. a PortSwigger lab) nothing is marked in or out. No ingest / map / notes yet.

Scaffolded from the official [`fastapi/full-stack-fastapi-template`](https://github.com/fastapi/full-stack-fastapi-template)
(MIT), trimmed to a local **no-auth** tool: no login/users/JWT/email, no
Traefik/HTTPS/Sentry, no production deploy compose.

## Stack

- **Backend:** FastAPI + SQLModel + Alembic, Postgres (`psycopg`). Serves the
  built SPA via `app.frontend(...)`.
- **Frontend:** React + TypeScript + Vite, Tailwind v4, TanStack Router +
  TanStack Query. Fonts (Hanken Grotesk, JetBrains Mono) self-hosted via
  Fontsource. Built with `bun` in Docker; served by the backend.
- **Packaging:** `docker compose` — services `db` (postgres:18) + `backend`,
  with a one-shot `prestart` that runs migrations before the backend starts.

## Run it

```bash
cp .env.example .env        # adjust POSTGRES_PASSWORD etc. (.env is gitignored)
docker compose up -d --build
```

Then open <http://localhost:8000>. The backend serves both the API and the SPA.

- Health check: <http://localhost:8000/api/v1/utils/health-check/> → `true`
- API docs: <http://localhost:8000/docs>
- Postgres is published on `localhost:5432` for local tooling. Both ports listen
  on `127.0.0.1` only (see `compose.yml`).

`docker compose up` runs, in order: `db` (waits for healthy) → `prestart`
(`alembic upgrade head`, then exits) → `backend` (waits for prestart to finish,
then `fastapi dev`). Stop with `docker compose down` (add `-v` to drop the DB
volume).

## Configuration

All config lives in `.env` (copy from `.env.example`). No secrets are committed.

| Variable            | Purpose                                                     |
| ------------------- | ---------------------------------------------------------- |
| `POSTGRES_PASSWORD` | Postgres password (used to build `DATABASE_URL`).          |
| `DATABASE_URL`      | Postgres DSN. In containers the host is `db`; locally `localhost`. |
| `LLM_BASE_URL`      | Local Ollama (OpenAI-compatible), used to extract scope.   |
| `LLM_MODEL`         | Default local model.                                       |
| `BURP_MCP_URL`      | Burp MCP server URL. Wired in a later ticket.              |

### Reaching Ollama (LAN)

Ollama runs on the LAN at `http://192.168.1.97:11434`
(model `huihui_ai/Qwen3.8-abliterated:latest`). Containers reach a LAN host
directly — **no special Docker networking is required**. Change `LLM_BASE_URL`
in `.env` to point elsewhere.

### Reaching Burp's MCP server (host loopback)

Burp's MCP server listens on the **host loopback**, `127.0.0.1:9876` (Streamable
HTTP at `/mcp`), with Burp's native approval gating. A container cannot reach the
host's `127.0.0.1`, so there are two supported options:

1. **Host-gateway alias (default, already wired).** The `backend` service
   declares `extra_hosts: "host.docker.internal:host-gateway"`, and
   `BURP_MCP_URL` defaults to `http://host.docker.internal:9876/mcp`. For this
   to work, **bind Burp's MCP server to a non-loopback address** (e.g. `0.0.0.0`
   or the host's LAN IP) in Burp's MCP settings, because a service bound only to
   `127.0.0.1` inside the host is not reachable via the gateway.
2. **Host networking.** Alternatively, run the backend with
   `network_mode: host` (Linux) and set `BURP_MCP_URL=http://127.0.0.1:9876/mcp`.
   This keeps Burp bound to loopback but gives the container the host's network
   namespace. (Not enabled by default; add it to `compose.yml` if you
   prefer this over option 1.)

Burp integration is **not wired in this ticket** — this is setup documentation
for the ingest ticket.

## Local development (without Docker)

Requires `uv` (Python) and `bun` or `npm` (frontend). With the `db` container
running (`docker compose up -d db`):

```bash
# Backend
cd backend
uv sync
uv run bash scripts/prestart.sh                   # alembic upgrade head
uv run fastapi dev                                # http://localhost:8000

# Frontend (separate terminal, hot reload on :5173, proxied to the API)
cd frontend && bun install && bun run dev
```

## Tests

Backend tests drive the real FastAPI app against Postgres (the single
integration seam; external systems are faked in later tickets). They use their
own database, named after the app's one plus `_test` (`app_test`), which the
test run creates and migrates. The app's data is not touched.

```bash
cd backend && uv run pytest
# or inside the container:
docker compose exec backend bash -c "uv run pytest"
```

## Regenerating the frontend API client

After backend route changes, regenerate the typed client from the OpenAPI schema
(the generated-client toolchain is kept for later tickets):

```bash
cd frontend && bun run generate-client
```
