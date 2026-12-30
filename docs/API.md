# NIRL Dashboard/API (V2)

Base: dashboard process (`python -m dashboard`, default `http://127.0.0.1:8765`).
Interactive OpenAPI docs at `/docs`, schema at `/openapi.json`, health at `/healthz`
(always open, for container healthchecks).

## Auth
If `NIRL_API_TOKEN` is set, every `/api/*` route and `/reports/{name}` download
requires `Authorization: Bearer <token>` (401 otherwise, constant-time compare).
Unset = open; keep the bind on localhost in that mode. HTML views are readable
without a token — use a TLS reverse proxy with auth before public exposure.

## HTML views (spec §12)
`/` Overview · `/repositories` (+`/{name}`) · `/claims` (+`/{claim_id}`) ·
`/findings` · `/benchmarks` · `/experiments` · `/evidence` (+`/{experiment_id}`) ·
`/security` · `/reports` · `/settings`. List views accept `?q=` search plus
view-specific filters (below).

## JSON API
| Route | Filters | Returns |
|---|---|---|
| `GET /api/summary` | — | counts, status/evidence/verdict/severity tallies, repo list |
| `GET /api/repositories` | `q`, `license` | scanned repos (commit, files, manifest hash…) |
| `GET /api/repositories/{name}` | — | repo + its claims/experiments/findings |
| `GET /api/claims` | `q`, `verdict`, `evidence_level`, `repository` | claim registry |
| `GET /api/claims/{claim_id}` | — | claim + linked evidence |
| `GET /api/findings` | `q`, `severity`, `repository` | parsed from FINDINGS.md |
| `GET /api/benchmarks` | `q`, `repository`, `claim_id`, `limit`≤10000 | numeric metrics from ledger raw results |
| `GET /api/experiments` | `q`, `status`, `evidence_level` | experiment monitor rows |
| `GET /api/evidence` | `q`, `status` | full signed ledger records |
| `GET /api/evidence/{experiment_id}` | — | one ledger record |
| `GET /api/security` | — | severity tallies, ledger head hash, config booleans |
| `GET /api/reports` | `q` | report files (name/size/mtime) |
| `GET /reports/{name}.md` | — | report download (traversal-safe) |
| `GET /api/settings` | — | non-secret runtime settings + data-source presence |
| `GET /api/charts/{name}` | — | `{labels, values}`; name ∈ claim_verdicts, findings_by_severity, status, evidence_levels, repository_files |
| `GET /api/export/{dataset}.json\|csv` | `q` | dataset ∈ repositories, claims, findings, benchmarks, experiments, evidence, reports |

Example:
```sh
curl -H "Authorization: Bearer $NIRL_API_TOKEN" \
  "https://lab.example.org/api/claims?verdict=REJECTED"
curl -H "Authorization: Bearer $NIRL_API_TOKEN" -O \
  "https://lab.example.org/api/export/findings.csv"
```
Data is read live from `evidence/claims.json`, `evidence/ledger/ledger.jsonl`,
`evidence/manifests/scan.json`, `FINDINGS.md`, `reports/` — the API never writes.
