# Changelog

## G0 review fixes — 2026-12-31
- Claims consistency: POCKET-APK-DEVICE verdict in evidence/claims.json
  corrected INCONCLUSIVE -> NOT_RUN (original preserved in
  verdict_correction), matching claims-v31.json; counts now agree
  10 CONFIRMED / 8 REJECTED / 3 INCONCLUSIVE / 1 NOT_RUN. Regression test
  tests/test_claims_consistency.py.
- CI: every workflow installs from pyproject (`pip install -e ".[dev]"`)
  instead of hand-written unpinned package lists; lint runs
  `ruff check .` (whole repo, ruff version pinned in pyproject) and the
  5 F401 findings are fixed. pip-audit uses --skip-editable (project
  itself is not on PyPI).
- Added MIT LICENSE (previously missing).

## v4.0.0-omega — 2026-12-30
- NIRL Omega cosmic-scale expansion (Omega1-Omega8): universal research
  registry (22 targets), data federation connectors with real public-API
  queries (NOAA/CERN/UniProt/Crossref PASS; NASA HTTP 503, ESA and
  Materials Project NOT_RUN - no data fabricated), 31 named research
  institutes (spec says 30, enumerates 31; discrepancy recorded;
  20 simulation_e1 / 8 data_federation / 3 not_run), cosmic knowledge
  graph with provenance + competing theories + causation guard,
  hypothesis engine (AI proposer cannot certify; E4 unaffiliated only),
  13 E1 simulation labs with analytic baselines (CHSH |S|=2.825, Ising,
  LCDM age 13.80 Gyr, Goldbach finite check labelled not-a-proof, ...),
  unknown phenomena registry, compute adapters (CPU PASS; GPU/NPU/FPGA/
  photonic/cloud/Android/Docker/Lean NOT_RUN), governance gates
  (human-subject/wet-lab blocked), public portal rendered from real data.
  Evidence ledger 30 -> 51 signed records, verify valid; old evidence
  never overwritten. See docs/OMEGA-IMPLEMENTATION.md.
## v3.1.0 — 2026-12-30
- Universal Research Expansion: 16 research domains with methodology/protocols/
  acceptance criteria; universal target registry (15 target types, 22 targets
  incl. all 16 Neuralese repos with scanned commit SHAs); claim intelligence
  (10 statuses incl. UNVERIFIED/REGISTERED/TESTING/RETRACTED, PASS gate enforced,
  22 claims migrated with legacy verdicts preserved, missing fields null);
  universal experiment engine (12 components, reproducible manifests);
  benchmark matrix 6 suites executed on the audit VM and recorded in the signed
  ledger (24 -> 30 records, verify valid, head c73f626c0b43): mathematical E1
  (RK4 order 4.02-4.06), AI capability E2 (embedding retrieval recall@1 0.836,
  llama.cpp+Bonsai-4B generation 5.7 t/s; OLMoE/cloud NOT_RUN), scientific E1
  synthetic, security E1 (9/9 checks on the v3 runner), hardware E2
  (matmul 3.03 GFLOPS, memory bandwidth 44.7 GB/s on shared VM),
  reproducibility E1 (cross-platform/clean-venv NOT_RUN). No aggregate score.
- Model adapter hub (12 providers, capability profiles, cost/rate-limit,
  env-only credentials; cloud NOT_RUN without keys/network opt-in), dataset
  provenance (real_emb2000 + AG News registered with hashes, licenses unknown),
  hardware profiler + distributed lab, security lab, cross-lab reviewer
  (5 layers, E4 self-certification blocked in code), conflict registry,
  reproduction manager (bundle create/verify/extract tested), evidence portal
  with RBAC, API groups /api/v1/{targets,claims,experiments,benchmarks,models,
  datasets,hardware,evidence,reviews,reproductions,reports}.
- Tests: 144 passed. Acceptance: docs/V31-ACCEPTANCE.md
  (NOT_RUN: Android physical device, cloud/GPU cluster, E4 independent
  reproduction, Docker container execution on this VM).
## v3.0.0 — 2026-12-30
- Deep research lab upgrade: fail-closed Docker sandbox + hardened runner
  (no shell, executable allowlist, minimal env, post-merge credential filter,
  killpg timeout), original-code adapter contract (NTP/UCB), claim intelligence
  (27-field schema, preregistration enforcement, claim-to-code graph
  146 nodes/227 edges, independent review + COI), mathematical engine
  (SymPy/mpmath symbolic + counterexample search; Lean backend NOT_RUN),
  dashboard 10 -> 17 views, evidence anchoring + key registry.
- Real experiments appended to signed ledger (16 -> 24 records, verify valid):
  HoloNeuralese real-embedding anchor E2 PASS (Top-1 0.9872+-0.0041 held-out),
  HRR capacity on real vectors E2 FAIL at K=d/21 (0.8215 < 0.95, Gaussian
  baseline better), JKO bridge E2 (0.9744, claim threshold 99.75% not met),
  JEPA synthetic E1, NTP RFC vectors E1 PASS / auth-default E1 FAIL /
  original-path E0 NOT_RUN (no Docker), UCB privacy E1 FAIL (Gram attack
  Top-1 1.000 after rotation; not differential privacy).
- Tests: 106 passed, 1 skipped. Acceptance: docs/ACCEPTANCE-V3.md
  (PARTIAL: container execution, E3 promotion, external anchoring independence;
  NOT_RUN: Android physical device, E4 independent reproduction).
## v2.0.0 — 2026-12-30
- V2 platform: backend API/DB/auth, dashboard 10 views, Android APK + Termux client,
  evidence schemas/checkpoints, claim registry V2 (22 claims), Phase 3-4 independent
  benchmarks (8 repos, E1), 9 CI workflows, Docker Compose, pinned deps (pip-audit clean).
- Tests: 65 passed. Ledger: 16 signed records, verify valid.
## v1.1.0 — 2026-12-30
- Phase 2 independent suites executed and recorded in the signed ledger (E1):
  JEPA SJ-1/SJ-1b/SJ-2/SJ-3 + EDMD-vs-MLP pendulum; JKO bridge/relay/anchor/leakage
  (claim 99.75% INCONCLUSIVE — no embedding data in repo); stego-SSPJ tail channel,
  SSPJ hard/soft, adaptive attacker, distribution shift (stealth/utility REJECTED as general claims).
- Claim registry expanded 5 -> 12 claims; `nirl.py bench-phase2` CLI; reports/dashboard refreshed.
## v1.0.0 — 2026-12-30
- Full NIRL build per Master Build Specification v1.0: scanner (16 repos, commit SHA +
  SHA-256 manifests), source/security/mathematical/scientific auditors, claim registry,
  benchmark + reproduction engines, Ed25519-signed hash-chained evidence ledger,
  FastAPI dashboard, Docker sandbox config, PC/Android docs, CI.
- Phase-1 independent suites executed and recorded in the ledger (E1):
  HoloNeuralese HRR capacity/redaction/stego, Neuralese SDK RFC 7748/8439/5869 +
  MITM/nonce/replay probes, UCB Gram/noise/adaptive privacy attacks (3 seeds).
- 12-section reports for all 16 repositories + overall report.
- Round-1 audits (audits/, FINDINGS.md, methodology/) preserved and integrated.
