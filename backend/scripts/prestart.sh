#! /usr/bin/env bash

set -e
set -x

# Run migrations
alembic upgrade head

# Bring the maps up to date with the rules of this version
python -m app.app_map
