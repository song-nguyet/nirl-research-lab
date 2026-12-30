# NIRL Dashboard V2 (spec §12)

FastAPI + Plotly, server-rendered, reads real evidence files read-only
(`evidence/claims.json`, `evidence/ledger/ledger.jsonl`,
`evidence/manifests/scan.json`, `FINDINGS.md`, `reports/*.md`).

## Run
```sh
python -m dashboard                 # http://127.0.0.1:8765
python -m dashboard --host 0.0.0.0 --port 8765   # LAN (set NIRL_API_TOKEN first)
python nirl.py dashboard            # existing CLI, port 8765
uvicorn dashboard.app:app --port 8765
```
Requires: fastapi, uvicorn, plotly (charts degrade to tables if plotly absent;
chart JS loads from the Plotly CDN, so charts need internet in the browser —
all data tables/APIs work offline).

## 10 views
Overview `/` · Repository Explorer `/repositories` (+`/{name}` drill-down) ·
Claim Registry `/claims` (+`/{claim_id}`) · Audit Findings `/findings` ·
Benchmark Center `/benchmarks` · Experiment Monitor `/experiments` ·
Evidence Ledger `/evidence` (+`/{experiment_id}`) · Security Center `/security` ·
Reports `/reports` (download `/reports/{name}.md`) · System Settings `/settings`.
Every list view has server-side search (`?q=`) and filters; JSON API mirrors
them under `/api/*` (see docs/API.md), plus `/api/charts/{name}` series and
`/api/export/{dataset}.json|csv`.

## Auth
Set `NIRL_API_TOKEN` to require `Authorization: Bearer <token>` on `/api/*`
and report downloads (Android/PC clients send it). Unset = open, localhost
only. HTML views are not token-gated — use a TLS reverse proxy + auth before
any public exposure. Secrets are never rendered (settings shows booleans only).
