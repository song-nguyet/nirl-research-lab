# NIRL v3.1 acceptance (spec section 19) — final, 2026-12-30

Evidence-based statuses. NOT_RUN/PARTIAL are stated, not rounded up.
Full test suite: 144 passed. Evidence ledger: 30 signed records, verify valid,
head c73f626c0b43.

| # | Condition | Status | Evidence |
|---|---|---|---|
| 1 | Every target has a unique ID | PASS | universal_target_registry: 22 targets, duplicate/invalid ID rejected by code + tests |
| 2 | Every important claim links to evidence | PARTIAL | 22 claims migrated with evidence references where they existed; fields absent in source are null + missing_fields, not fabricated |
| 3 | Every experiment has a reproducible manifest | PASS | universal_experiment_engine manifest hash/seed/env/params + tamper detection tested |
| 4 | Every benchmark records baselines and conditions | PASS | 6 suites in evidence/raw_results/v31-benchmarks.json, each with baseline/conditions/seeds; aggregate_score null |
| 5 | Every dataset has provenance | PARTIAL | real_emb2000 + AG News registered with SHA-256; origin/license unknown and recorded as unknown |
| 6 | Every model has version metadata | PARTIAL | 12 provider adapters with version fields; local GGUF files recorded by path/size/mtime; cloud models NOT_RUN |
| 7 | Every result has an Evidence Ledger record | PASS | 6 v3.1 benchmark suites appended as signed records 25-30, chain verify valid |
| 8 | Negative results are preserved | PASS | Legacy FAIL/INCONCLUSIVE verdicts kept; NOT_RUN items (OLMoE, cloud, cross-platform) recorded |
| 9 | External reviews include conflict declarations | PASS (mechanism) | cross_lab_reviewer + conflict_registry enforce declaration fields; no external review has occurred yet |
| 10 | E4 requires independent reproduction | PASS (gate) | Self-certification and wrong-layer E4 blocked in code + tests; E4 itself NOT_RUN |
| 11 | Original Neuralese repositories remain unchanged | PASS | Read-only snapshots/manifests only; no writes to the 16 repos |
| 12 | No unsupported PASS or certification claims | PASS | Claim PASS gate enforced; benchmark PASS only with raw results in ledger |
| 13 | Security controls are tested, not merely documented | PASS | Security suite 9/9 checks on the real v3 runner; credential-leak, fail-closed, traversal tests |
| 14 | PC, Android and Cloud interfaces tested in intended environments | PARTIAL/NOT_RUN | PC/VM tested (144 tests, benchmarks, API); Android physical device NOT_RUN; Cloud/GPU cluster NOT_RUN; Docker container execution NOT_RUN (no daemon on VM) |
