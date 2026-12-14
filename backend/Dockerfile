FROM oven/bun:1 AS frontend-build

WORKDIR /app

WORKDIR /app/frontend

COPY frontend/package.json frontend/bun.lock ./

RUN bun install --frozen-lockfile

COPY ./frontend /app/frontend

ARG VITE_API_URL=

RUN bun run build


FROM python:3.14

ENV PYTHONUNBUFFERED=1

# Install uv
# Ref: https://docs.astral.sh/uv/guides/integration/docker/#installing-uv
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /uvx /bin/

# Compile bytecode
# Ref: https://docs.astral.sh/uv/guides/integration/docker/#compiling-bytecode
ENV UV_COMPILE_BYTECODE=1

# uv Cache
# Ref: https://docs.astral.sh/uv/guides/integration/docker/#caching
ENV UV_LINK_MODE=copy

WORKDIR /app/backend/

# Place executables in the environment at the front of the path
# Ref: https://docs.astral.sh/uv/guides/integration/docker/#using-the-environment
ENV PATH="/app/backend/.venv/bin:$PATH"

# Install dependencies
# Ref: https://docs.astral.sh/uv/guides/integration/docker/#intermediate-layers
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    --mount=type=bind,source=backend/pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project

COPY ./backend/scripts /app/backend/scripts

COPY ./backend/pyproject.toml ./backend/uv.lock ./backend/.python-version ./backend/alembic.ini /app/backend/

COPY ./backend/app /app/backend/app

# Tests are in the image so `docker compose exec backend uv run pytest` works:
# today this image is only used for local development.
# FUTURE: if the image is ever distributed or deployed, split it into dev, test
# and production stages; production gets no tests and uses `uv sync --no-dev`.
COPY ./backend/tests /app/backend/tests

COPY --from=frontend-build /app/backend/app/frontend /app/backend/app/frontend

# Sync the project
# Ref: https://docs.astral.sh/uv/guides/integration/docker/#intermediate-layers
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

CMD ["fastapi", "run", "--workers", "4"]
