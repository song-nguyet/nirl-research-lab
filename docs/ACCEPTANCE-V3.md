# NIRL v3.0 acceptance (spec Part XV) — verified 2026-12-30

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Existing v2 functionality operational | PASS | Full suite 106 passed, 1 skipped (`.venv`); v2 API/dashboard tests included |
| 2 | All 16 repo snapshots have recorded commit SHAs | PASS | `evidence/manifests/scan.json` (v2 scan, 16/16) |
| 3 | Original repositories unchanged | PASS | Read-only snapshots only; no writes to originals |
| 4 | Claim-to-code traceability works | PASS | `core/claim_intelligence/graph.py`, `evidence/claim-graph-v3.json` (146 nodes/227 edges); findings: 22/22 claims lack source_file, 5 without test mention |
| 5 | Preregistration enforced for E2/E3 | PASS (mechanism) | `core/claim_intelligence/preregistration.py` + tests; note: v3 E2 records were run before preregistration records existed — recorded honestly, not retro-fitted |
| 6 | Sandbox isolation tested | PARTIAL | Fail-closed tested (NOT_RUN without Docker, flags unit-tested); container execution NOT tested — VM has no Docker CLI/daemon |
| 7 | Host credentials cannot reach experiment processes | PASS | Runner env allowlist + post-merge credential filter, tested incl. env_extra injection |
| 8 | Original-code adapters work | PARTIAL | Contract + NTP/UCB adapters + manifest verification tested; original-path execution NOT_RUN (no Docker) |
| 9 | Real-data E2 experiments recorded | PASS | Ledger 24 records: Holo anchor E2 PASS (0.9872±0.0041), Holo HRR real-vector E2 FAIL at K=18 (0.8215), JKO bridge E2 PASS operational / claim threshold 99.75% not met |
| 10 | E3 statistical requirements enforced | PARTIAL | Stats helpers (CI/effect size/power) + 5-seed runs; no claim promoted to E3 yet |
| 11 | Negative results preserved | PASS | FAIL records in ledger (HRR capacity, NTP auth-default, UCB privacy) |
| 12 | Evidence signatures verify | PASS | Ledger verify valid, 24 records, head `39767199d7bc93c8…` |
| 13 | External checkpoints independently anchored | PARTIAL | Signed anchor `evidence/ledger/anchor-v3.json` prepared for the v3.0.0 GitHub Release; anchoring is only as independent as GitHub itself — no third-party timestamp yet |
| 14 | Security tests execute | PASS | `tests/test_v3_sandbox.py` 16 tests: shell injection, credential leakage, timeout/killpg, memory limit, escape paths |
| 15 | Privacy attacks execute | PASS | UCB suite: Gram/dictionary/adaptive/known-plaintext/cross-session/key-reuse/redaction; attack Top-1 = 1.000 after rotation; not DP |
| 16 | Reproduction bundles work in clean environments | PARTIAL | Reproduction docs/bundle mechanism from v2; clean-room rerun by external party not yet done |
| 17 | Android client tested on physical device | NOT_RUN | APK built/verified in v2; no physical-device test |
| 18 | Independent E4 reproduction documented where achieved | NOT_RUN | No independent reproduction yet; all records reviewer `nirl-lab*` |
| 19 | Public reports disclose limitations and conflicts | PASS | `docs/REVIEW-V3.md`, per-record limitations, this file |

Known limitations: no Docker on the lab VM (original-code execution and container
isolation untested), no Lean 4 (formal proof NOT_RUN; SymPy symbolic only),
no cargo/Rust, embedding checkpoint provenance incomplete, 16 claim fields
missing across all 22 claims, two local venvs with split dependencies.
