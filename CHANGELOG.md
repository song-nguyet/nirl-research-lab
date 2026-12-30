# Changelog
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
