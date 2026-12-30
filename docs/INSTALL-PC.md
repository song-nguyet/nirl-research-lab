# NIRL on PC (Windows / Ubuntu)

## Ubuntu / Debian
```sh
git clone https://github.com/song-nguyet/nirl-research-lab && cd nirl-research-lab
python3 -m venv venv && ./venv/bin/pip install numpy scipy fastapi "pydantic>=2" uvicorn pytest hypothesis httpx
./venv/bin/python -m pytest -q
./venv/bin/python nirl.py scan
./venv/bin/python nirl.py bench-phase1
./venv/bin/python nirl.py ledger verify
./venv/bin/python nirl.py report
./venv/bin/python nirl.py dashboard   # http://localhost:8765
```

## Windows (PowerShell)
```powershell
git clone https://github.com/song-nguyet/nirl-research-lab; cd nirl-research-lab
py -3.12 -m venv venv; .\venv\Scripts\pip install numpy scipy fastapi "pydantic>=2" uvicorn pytest hypothesis httpx
.\venv\Scripts\python -m pytest -q
.\venv\Scripts\python nirl.py scan
```
Docker (recommended for untrusted repos): `docker compose run --rm nirl scan` — network off,
read-only rootfs, CPU/RAM limits, no SSH keys or tokens mounted. See sandbox/README.md.
Optional heavy stack (PyTorch/scikit-learn/Rust+PyO3): `pip install .[ml]`; not required for Phase 1.
