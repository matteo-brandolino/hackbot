# Bug Bounty HackBot ("Interchange")

A local, single-user recon console for bug bounty on Intigriti. It ingests Burp
Suite traffic over the official PortSwigger MCP server, reconstructs a navigable
**map of the target application** (functional areas → logical endpoints), and
keeps human + AI notes attached to the exact evidence — all local-first and
human-in-the-loop. See `PRODUCT.md` and `.scratch/phase-1-foundation/spec.md`.

**Phase 1, all tickets done**: create projects and, optionally, give each one a
scope. Paste the program rules, let the local AI propose host and path patterns,
correct them and confirm: only confirmed patterns take effect. Without a scope
(e.g. a PortSwigger lab) nothing is marked in or out. **Sync Burp** imports the
proxy history, leaving out-of-scope traffic and noise in Burp, and each request
opens with its raw request and response. The noise filter is editable per project.
The **map** groups the traffic into endpoints (`/user/{id}`) and areas, which you
can correct by hand; the local AI can suggest areas by purpose, for you to accept,
rename or dismiss. You can write Markdown notes on
the project, an area, an endpoint or a request. The local AI can comment on an
endpoint or a request; its suggestions become notes only when you confirm them.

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
| `LLM_BASE_URL`      | Local Ollama (OpenAI-compatible). Default for Settings.    |
| `LLM_MODEL`         | Model. Default for Settings.                               |
| `LLM_CONTEXT_TOKENS` | Context of the model, 32768 if not set. Default for Settings. |
| `LLM_API_KEY`       | Only for a server that wants one. Never stored nor shown.  |
| `BURP_EXTENSION_URL` | Our Burp extension, tried first (`http://host:port`).     |
| `BURP_MCP_URL`      | Burp's MCP server, the fallback (`http://host:port/mcp`).  |

### Reaching Ollama (LAN)

Ollama runs on the LAN at `http://192.168.1.97:11434`
(model `huihui_ai/Qwen3.8-abliterated:latest`). Containers reach a LAN host
directly — **no special Docker networking is required**. Change `LLM_BASE_URL`
in `.env` to point elsewhere.

### Reaching Burp

HackBot reads the proxy history through its own Burp extension, **HackBot
Bridge**:

1. Build it and load it in Burp: [`burp-extension/README.md`](burp-extension/README.md).
2. Open a project. The header says **Burp connected** within 15 seconds.
3. Press **Sync Burp**, and answer in Burp: the sync waits up to 5 minutes.
   "Always Allow" skips the question next time.

**Without the extension** HackBot falls back to PortSwigger's official **MCP
Server** (BApp Store, `Enabled` in its `MCP` tab, left on `127.0.0.1:9876`), and
the header says so. That server cuts each exchange at about 5,000 characters and
leaves out time, port and scheme. Load the extension later and the next sync
completes what is still in Burp's history.

With Docker Desktop the container reaches the host's loopback through
`host.docker.internal`, so nothing has to be exposed on the network. With native
Docker Engine on Linux that name leads to the Docker bridge instead: run the
backend with `network_mode: host`, and set `BURP_EXTENSION_URL=http://127.0.0.1:9877`
and `BURP_MCP_URL=http://127.0.0.1:9876/mcp`.

**Without Burp**, stand-ins with invented traffic listen on the same ports: the
demo server in `burp-extension/README.md`, or for the MCP server:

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

After backend route changes, regenerate the typed client from the OpenAPI schema:

```bash
bash scripts/generate-client.sh
```

The script also stages the generated files, to keep them out of the changes to
review. It commits nothing.
