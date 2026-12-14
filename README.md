# Bug Bounty HackBot ("Interchange")

A local, single-user recon console for bug bounty on Intigriti. It ingests Burp
Suite traffic over the official PortSwigger MCP server, reconstructs a navigable
**map of the target application** (functional areas → logical endpoints), and
keeps human + AI notes attached to the exact evidence — all local-first and
human-in-the-loop. See `PRODUCT.md` and `.scratch/phase-1-foundation/spec.md`.

**Phase 1, up to ticket 03**: create projects and, optionally, give each one a
scope. Paste the program rules, let the local AI propose host and path patterns,
correct them and confirm: only confirmed patterns take effect. Without a scope
(e.g. a PortSwigger lab) nothing is marked in or out. **Sync Burp** imports the
proxy history, and each request opens with its raw request and response. No noise
filter / map / notes yet.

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
| `BURP_MCP_URL`      | Burp MCP server URL (`http://host:port/mcp`).              |

### Reaching Ollama (LAN)

Ollama runs on the LAN at `http://192.168.1.97:11434`
(model `huihui_ai/Qwen3.8-abliterated:latest`). Containers reach a LAN host
directly — **no special Docker networking is required**. Change `LLM_BASE_URL`
in `.env` to point elsewhere.

### Reaching Burp's MCP server

1. In Burp, install **MCP Server** from the BApp Store and tick **Enabled** in its
   `MCP` tab. Leave it on `127.0.0.1:9876`: do not expose it on the network.
2. Open a project. The header says **Burp connected** within 15 seconds.
3. Press **Sync Burp**. Burp asks whether to share the HTTP history: the sync waits
   for your answer (up to 5 minutes). "Always Allow" skips the question next time.

With Docker Desktop the container reaches the host's loopback through
`host.docker.internal` (the default `BURP_MCP_URL`). Burp only accepts local host
names, so the client presents itself as `localhost`. With native Docker Engine on
Linux that name leads to the Docker bridge instead: run the backend with
`network_mode: host` and `BURP_MCP_URL=http://127.0.0.1:9876/mcp`. To use another
port, change `BURP_MCP_URL` in `.env`.

**Limits of the official server.** It sends about 5,000 characters per exchange:
longer messages are stored cut, and marked as incomplete in the UI. It does not
send the time, the port or whether it was HTTPS.

**Without Burp**, a stand-in with invented traffic listens on the same port:

```bash
cd backend && uv run python -m tests.fake_burp
```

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
