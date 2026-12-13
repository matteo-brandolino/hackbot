# 01: Scaffold (trimmed template) + Docker/Postgres boots

**What to build:** `docker compose up` brings up the two services (Postgres + FastAPI backend serving the built frontend) and the empty app loads in the browser with the HackBot shell visible. The official `fastapi/full-stack-fastapi-template` is scaffolded and trimmed: no auth (no login/users/JWT/email), no Traefik/HTTPS/Sentry, no production deploy compose. A clean single initial Alembic migration runs on boot. The 3-pane shell renders with placeholder content in the chosen "Transit map" dark world.

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

- [ ] `docker compose up` starts `db` (postgres) + `backend`; how the backend reaches Burp's MCP server on the host loopback is documented (host networking, or a non-loopback bind + host-gateway alias); Ollama is on the LAN (`192.168.1.97:11434`, configurable) and needs nothing special.
- [ ] All auth removed (routes, models, deps, security, superuser seed, email/Mailpit); app boots without auth env vars.
- [ ] `alembic upgrade head` runs on prestart from a single freshly generated initial migration; DB reachable.
- [ ] Frontend built and served by the backend; opening the app shows the 3-pane shell (left nav / center inspector / right notes) with placeholders.
- [ ] UI designed with the `impeccable` skill in the confirmed "Transit map" dark world (ref sketch `.impeccable/mocks/decision/model-pick.html`); no generic layout.
- [ ] App is runnable/verifiable by hand at this increment, tests green.
