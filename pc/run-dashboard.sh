#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
PY=./venv/bin/python; [ -x "$PY" ] || PY=python3
exec "$PY" -m dashboard --host "${NIRL_HOST:-127.0.0.1}" --port "${NIRL_PORT:-8765}"
