# Windows PowerShell: venv + deps + tests (spec section 13 commands).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
py -3.12 -m venv venv
.\venv\Scripts\pip install --upgrade pip
.\venv\Scripts\pip install numpy scipy fastapi "pydantic>=2" uvicorn plotly pytest hypothesis httpx
.\venv\Scripts\python -m pytest -q
Write-Host "OK. Dashboard: .\venv\Scripts\python -m dashboard -> http://127.0.0.1:8765"
