#!/bin/sh
# Ubuntu/Debian: venv + deps + tests (spec section 13 commands).
set -eu
cd "$(dirname "$0")/.."
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install numpy scipy fastapi "pydantic>=2" uvicorn plotly pytest hypothesis httpx
./venv/bin/python -m pytest -q
echo "OK. Dashboard: ./venv/bin/python -m dashboard  -> http://127.0.0.1:8765"
