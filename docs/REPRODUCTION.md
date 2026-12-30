# External reproduction procedure (E4)
1. Clone this repo and the audited repo at the recorded commit SHA (evidence/manifests/scan.json).
2. Verify the source manifest SHA-256 matches; original repos are read-only.
3. Install per docs/INSTALL-PC.md in a disposable Docker container (network off).
4. Run `python nirl.py bench-phase1` (fixed seeds) and `python -m pytest -q`.
5. Compare your raw results with evidence/ledger/ledger.jsonl using
   core.experiment_runner.runner.compare_results; record differences, do not delete failures.
6. Sign your own evidence record with your own Ed25519 key and publish the ledger head hash
   independently (that anchoring is what makes the chain tamper-evident against full rewrites).
Author-run experiments are never independent reproduction. E4 requires a third party.
