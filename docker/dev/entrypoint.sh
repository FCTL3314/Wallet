#!/bin/sh
set -e

if [ "$1" = "uv" ]; then
    exec "$@"
fi

echo "Running database migrations..."
uv run alembic upgrade head

echo "Loading dev fixtures..."
uv run python -m app.infrastructure.fixtures dev || \
    echo "WARNING: fixture loading failed — starting with whatever is in the database."

echo "Starting server..."
exec uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 "$@"
