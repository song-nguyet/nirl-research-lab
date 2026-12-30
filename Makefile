# NIRL V2 developer/operator targets. PYTHON defaults to the lab venv if present.
PYTHON ?= $(shell test -x ../.venv/bin/python && echo ../.venv/bin/python || echo python3)
PIP ?= $(PYTHON) -m pip

.PHONY: install test lint typecheck security dashboard api docker worker docs-check apk clean
install:
	$(PIP) install numpy scipy fastapi "pydantic>=2" uvicorn plotly pytest hypothesis httpx ruff mypy bandit pip-audit pyyaml

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check dashboard/ android/nirl_client.py scripts/ tests/test_dashboard_v2.py

typecheck:
	$(PYTHON) -m mypy --ignore-missing-imports --follow-imports=skip dashboard/ scripts/

security:
	$(PYTHON) -m bandit -r dashboard/ scripts/ android/nirl_client.py -ll
	$(PYTHON) -m pip_audit --strict || true

dashboard:
	$(PYTHON) -m dashboard --host $${NIRL_HOST:-127.0.0.1} --port $${NIRL_PORT:-8765}

api:
	$(PYTHON) -m dashboard --host $${NIRL_HOST:-127.0.0.1} --port $${BACKEND_PORT:-8000}

worker:
	$(PYTHON) scripts/worker.py --check

docs-check:
	$(PYTHON) scripts/check_docs.py

docker:
	docker compose config -q && docker compose build

apk:
	cd android && ./build-apk.sh

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
