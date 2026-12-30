$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$port = if ($env:NIRL_PORT) { $env:NIRL_PORT } else { "8765" }
.\venv\Scripts\python -m dashboard --host 127.0.0.1 --port $port
