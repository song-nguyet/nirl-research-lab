# Evidence policy (NIRL v3.1)

## Levels
- **E0** source/CI inspection · **E1** unit/synthetic reimplementation ·
  **E2** real models/data · **E3** held-out + baselines + multi-seed + stats ·
  **E4** independent third-party reproduction.
- A result is labelled with the level it actually reached; synthetic (E1)
  numbers are never presented as real-model (E2+) evidence.

## Hard rules
1. Never PASS without running. `NOT_RUN` is a first-class, honest status.
2. PASS requires acceptance criteria registered **before** the run, every
   criterion recorded met, and ≥1 evidence record
   (`nirl.claim_intelligence.set_status` enforces this).
3. Failed/inconclusive results are never deleted or overwritten; corrections
   are new records that reference the old ones.
4. Author-run experiments are never called independent reproduction (E4
   requires a party other than the claim's author and the lab).
5. Unknown facts are explicit `null` and listed in `missing_fields`;
   migration never invents authors, metrics, hashes or criteria.
6. Every evidence record names its provenance: target + version/commit,
   method, dataset, seeds, environment, and raw-results reference.
7. Ledger records are hash-chained and Ed25519-signed; the head hash must be
   anchored independently — a chain alone does not stop a full rewrite.
