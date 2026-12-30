# NIRL v3.1 implementation report — final (coordinator finalizes numbers)

Date: 2026-12-30. Base: v3.0.0 (FastAPI backend 20 endpoints /api/v1,
dashboard 17 views, Ed25519 hash-chain ledger 24 records, fail-closed
sandbox, Android APK org.nirl.client). Worker C scope only; evidence ledger
NOT appended (md5 unchanged during worker-C tests), nothing pushed.

## Modules added (all under `nirl/`, one `__init__.py` each)

| Module | What it does |
|---|---|
| `control_plane` | Project/claim/experiment state machines (illegal transitions raise), priority scheduler, review orchestration via cross_lab_reviewer; runner exceptions become NOT_RUN, never PASS |
| `security_lab` | Threat model (T1–T8), least-privilege roles, credential isolation (env allowlist scrubbing), fail-closed SandboxPolicy reusing v3.0 docker probe, network/resource/filesystem policies, secret + dependency scanning, deterministic fuzzing interface, hash-chained audit log, checksum backup/restore |
| `conflict_registry` | COI declarations (append-only JSONL optional), conflict check (self/affiliation/relationship/financial), public COI view |
| `cross_lab_reviewer` | 5 layers with evidence caps (Automated≤E1, Internal≤E2, Cross-Lab/External≤E3, Independent Reproduction≤E4); declaration completeness; E4 requires independent layer + COI on file + no conflict + not own work |
| `reproduction_manager` | Zip bundle: manifest.json (per-file SHA-256 + manifest hash), INSTRUCTIONS.md, REVIEWER-TEMPLATE.md, result-submission schema; verify + zip-slip-guarded extract; secret payloads refused |
| `evidence_engine` | Read-only claims/ledger loading, independent hash-chain verify, Ed25519 signed manifests (core ed25519), external-anchor interface (`AnchorBackend` protocol; `LocalFileAnchor` labelled non-external), signed checkpoints, export/import |
| `evidence_portal` | 10 sections (projects/claims/experiments/benchmarks/ledger/reproductions/reports/reviewer statements/COI/retractions) from real data; RBAC public/private; private-field stripping + secret redaction; `PublicEvidencePortal` pins public role |
| `reporting_engine` | Markdown + JSON report from real data; negative results and limitations always disclosed |
| `api` | Section-17 router: targets/claims/experiments/benchmarks/models/datasets/hardware/evidence/reviews/reproductions/reports; bearer auth (constant-time), writes fail-closed without token, sliding-window rate limit, pydantic validation, audit trail, OpenAPI. Mount in fresh app or under prefix — group names overlap v3.0 routes by spec design |
| `dashboard` | Portal-backed view registry layered on v3.0 17 views + summary cards from real data |
| `mobile` | org.nirl.client contract/manifest; `physical_device_tested: False` |
| `integrations` | PC/Android integration docs + honest status registry (cloud: not-deployed, CVE/anchor: interface-only) |

Note: `nirl/__init__.py` (package shim re-exporting legacy `nirl.py:main`)
was created by another worker; worker C did not modify it. Without it the
package would shadow the v3.0 CLI module.

## Tests (real runs, `.venv` python)

- `tests/test_v31_portal.py`: **15 passed** — credential env isolation,
  fail-closed sandbox, path traversal/symlink, secret/dependency scanning,
  fuzzing, audit chain, backup/restore, E4 self-certification/COI/layer
  rules, control-plane workflow, reproduction bundle clean-dir roundtrip +
  tamper rejection, signed manifest/checkpoint/export-import on real data
  (22 claims, 24 ledger records, chain valid), portal RBAC/redaction,
  reporting, API groups/auth/validation/rate-limit/OpenAPI, dashboard/
  mobile/integrations interfaces.
- Regression spot-check: `test_backend_v2 + test_dashboard_v2 + test_nirl`:
  **49 passed**. Full-suite final number: coordinator.
- Ledger file md5 identical before/after worker-C tests (read-only use).

## Honest limits

- Android physical-device test: NOT_RUN. Cloud deployment: none.
  Independent E4 reproduction: not achieved; only the gate is enforced.
- Docker absent on lab VM: container execution untested; fail-closed
  NOT_RUN path tested.
- External anchoring: interface only beyond v3.0 GitHub-release anchor.
- CVE lookup: pluggable interface; offline unpinned/insecure-source checks run.
- API models/datasets/hardware groups expose only recorded data (models may
  be empty — stated in response, not fabricated).
- Acceptance doc conditions reconstructed from task scope (spec section 19
  text not in repo) — coordinator to reconcile.


## Coordinator final numbers (2026-12-30)
- Full test suite: 144 passed (venv, after pip install -e ".[dev]").
- Evidence ledger: 24 -> 30 signed records (6 v3.1 benchmark suites), verify
  valid, head c73f626c0b43.
- Benchmarks: mathematical E1 PASS, AI capability E2 PASS (retrieval
  recall@1 0.836; llama.cpp+Bonsai generation 5.7 t/s), scientific E1 PASS
  (synthetic), security E1 PASS (9/9), hardware E2 PASS (3.03 GFLOPS matmul,
  44.7 GB/s memory bandwidth, shared VM), reproducibility E1 PASS.
- NOT_RUN preserved: OLMoE/slim-arc, cloud adapters, cross-platform,
  clean-venv install, Android physical device, Docker execution, E4.
- Acceptance: docs/V31-ACCEPTANCE.md (spec section 19, 14 conditions).
