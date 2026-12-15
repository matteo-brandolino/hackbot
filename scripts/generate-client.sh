#! /usr/bin/env bash

set -e
set -x

cd backend
FASTAPI_ENV=development uv run python -c "import app.main; import json; print(json.dumps(app.main.app.openapi()))" > ../openapi.json
cd ..
mv openapi.json frontend/
cd frontend
bun run generate-client
bun run lint

# Stage the generated files, so that `git diff` and the editor's list of changes
# show only the code to review.
git add src/client src/routeTree.gen.ts
