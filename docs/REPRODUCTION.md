# External reproduction guide (E4)

Goal: an independent third party re-runs NIRL checks and confirms or refutes
results. Author-run experiments are never independent reproduction; E4 requires
a reviewer with no authorship stake (declare interests per
[CONFLICT-OF-INTEREST.md](CONFLICT-OF-INTEREST.md), report with
[REVIEW-TEMPLATE.md](REVIEW-TEMPLATE.md)).

## Procedure
1. Clone this repo; record its commit SHA. Clone each audited repo at the exact
   commit in `evidence/manifests/scan.json`; audited repos are read-only.
2. Verify source manifests: `python nirl.py manifest <path>` and compare
   SHA-256 with `scan.json`. Mismatch = stop, report it; do not "fix" sources.
3. Install in a disposable environment (Docker sandbox, network off):
   see [INSTALL-PC.md](INSTALL-PC.md). Record OS/Python/package versions.
4. Run `python -m pytest -q`, `python nirl.py bench-phase1`,
   `python nirl.py bench-phase2`, `python nirl.py ledger verify` (fixed seeds).
5. Compare raw results with `evidence/ledger/ledger.jsonl`
   (`core.experiment_runner.runner.compare_results`). Record every difference;
   never delete failed runs. Note hardware differences that could explain
   timing/statistical drift; rerun with ≥3 seeds before calling a mismatch.
6. Classify each claim CONFIRMED / REJECTED / INCONCLUSIVE at its evidence
   level (E0 source/CI · E1 unit/synthetic · E2 real models/data · E3 held-out
   + baselines + multi-seed + stats · E4 this independent reproduction).
   Never upgrade a level beyond what you actually ran.
7. Sign your own evidence record with your own Ed25519 key and publish the
   ledger head hash independently (anchoring is what makes the chain
   tamper-evident against full rewrites; SHA-256 chaining alone is not).
8. Submit the review using [REVIEW-TEMPLATE.md](REVIEW-TEMPLATE.md), including
   environment, commands, raw outputs or hashes, and conflicts of interest.
