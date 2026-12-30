# NIRL on PC (Windows / Ubuntu) — spec §13

Requirements: Python 3.12 (3.11+ works), git. Optional: Docker for sandboxing
untrusted audited code, JDK 17 + Android SDK only to rebuild the APK.

## Ubuntu / Debian
```sh
git clone https://github.com/song-nguyet/nirl-research-lab && cd nirl-research-lab
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install numpy scipy fastapi "pydantic>=2" uvicorn plotly pytest hypothesis httpx
./venv/bin/python -m pytest -q
./venv/bin/python nirl.py scan
./venv/bin/python nirl.py bench-phase1
./venv/bin/python nirl.py ledger verify
./venv/bin/python nirl.py report
./venv/bin/python -m dashboard        # http://127.0.0.1:8765
```
Shortcut: `sh pc/install.sh`, then `sh pc/run-dashboard.sh`, or `make install test dashboard`.

## Windows (PowerShell)
```powershell
git clone https://github.com/song-nguyet/nirl-research-lab; cd nirl-research-lab
py -3.12 -m venv venv
.\venv\Scripts\pip install --upgrade pip
.\venv\Scripts\pip install numpy scipy fastapi "pydantic>=2" uvicorn plotly pytest hypothesis httpx
.\venv\Scripts\python -m pytest -q
.\venv\Scripts\python nirl.py scan
.\venv\Scripts\python nirl.py ledger verify
.\venv\Scripts\python -m dashboard    # http://127.0.0.1:8765
```
Shortcut: `powershell -ExecutionPolicy Bypass -File pc\install.ps1`.

## Exposing beyond localhost
Default bind is 127.0.0.1. Before LAN/internet exposure: set a token and TLS.
```sh
export NIRL_API_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
./venv/bin/python -m dashboard --host 0.0.0.0 --port 8765
```
`/api/*` and report downloads then require `Authorization: Bearer <token>`;
HTML views are not token-gated, so put a TLS reverse proxy with auth in front
for anything beyond a trusted LAN. See [API.md](API.md) and
[../deployments/README.md](../deployments/README.md) for Docker deployment.

Docker (recommended for untrusted repos): `docker compose --profile sandbox run --rm sandbox scan`
— network off, read-only rootfs, CPU/RAM/pids limits, no SSH keys/tokens mounted.
Optional heavy stack (PyTorch/scikit-learn): `pip install .[ml]`; not required.
