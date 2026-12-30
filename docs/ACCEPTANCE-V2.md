# NIRL V2 Acceptance Criteria (§17) — verified 2026-12-30 on audit VM
1. Fresh installation: PASS — clean venv `pip install -e ".[dev]"`, `nirl.py init`, `db upgrade`.
2. Database migrations: PASS — Alembic 0001 creates 20 tables, downgrade tested.
3. Repository scanning: PASS — 16/16 repos, commit SHA recorded (Phase 1).
4. SHA-256 manifests: PASS — per-repo manifests in evidence/manifests/.
5. Claim registry: PASS — 22 claims, V2 fields, schema-valid.
6. Sandbox execution: PARTIAL — rlimits/timeout/credential-filtered env run for real;
   Docker container isolation NOT executed (no daemon on VM), config + CI build provided.
7. Evidence Ledger: PASS — 16 records, JSONL, hash chain, JSON Schema.
8. Digital signatures verify: PASS — Ed25519, ledger verify valid, tamper detection tested.
9. Benchmarks execute: PASS — Phase 1-4 suites run, results in ledger (E1 synthetic).
10. Reports generate: PASS — Markdown/HTML/JSON + minimal PDF (Latin-1 limitation).
11. Dashboard operates: PASS — 10 views, real data, export JSON/CSV, token auth tested.
12. API documentation: PASS — OpenAPI at /openapi.json (20 paths), docs/API.md.
13. Docker deployment: PARTIAL — compose YAML validated (5 services); build/smoke in CI,
    not executed on this VM (no Docker daemon).
14. CI/CD passes: NOT VERIFIED locally — 9 workflows + umbrella defined, pinned actions;
    first run happens on push. Local equivalents: pytest 65 passed, ruff clean,
    bandit -ll clean (2 justified nosec), pip-audit no known vulnerabilities.
15. PC documentation: PASS — docs/INSTALL-PC.md (Windows/Ubuntu).
16. Android client connects: PARTIAL — APK built+signature-verified, Termux client
    smoke-tested against real server; APK not tested on a physical device.
17. Backup and restore: PASS — SQLite backup/restore roundtrip tested; PostgreSQL via pg_dump (untested).
18. Original repositories unchanged: PASS — read-only throughout, SHAs recorded.
19. Results genuine: PASS — no fabricated runs; NOT_RUN/INCONCLUSIVE kept explicit.
20. External reproduction: PASS (procedure) — docs/REPRODUCTION.md + review template;
    no E4 claim: no third-party reproduction has happened yet.
