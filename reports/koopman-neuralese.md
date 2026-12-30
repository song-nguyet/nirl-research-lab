# NIRL Audit Report — koopman-neuralese

## 1. Executive Summary

Repository `koopman-neuralese` audited by NIRL (independent lab). Commit `cbc0a249f02e` (2026-12-29T11:41:02Z), 25 files, license MIT, manifest SHA-256 `9124ef18b96c500f…`. 1 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: False, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 3, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 2, '.rs': 4, '.html': 2, '.wasm': 1, '.tex': 1, '.py': 1, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `KOOPMAN-EDMD` [CONFIRMED] EDMD with polynomial dictionary recovers eigenvalues {1,0.9,0.81,0.8} and 20-step held-out rollout RMSE far below linear DMD/persistence

## 7. Benchmark Results

- a7456e2c20da4063 [E1/PASS] {'per_seed': [{'seed': 0, 'edmd_rmse': 2.6361701771940493e-15, 'edmd_noisy_train_rmse': 0.007693316563044389, 'dmd_rmse': 0.4672858872838864, 'persistence_rmse'

## 8. Reproduction Results

Author-run results are never labelled independent reproduction (spec rule). E4 requires a third party.

## 9. Evidence Ledger

1 records in evidence/ledger/ledger.jsonl (hash-chained, Ed25519-signed).

## 10. Limitations

Round-1 audit; see audits/ file for this repository. Failed results are preserved, never deleted.

## 11. Recommendations

See FINDINGS.md severity table; fix Critical/High findings before private-data use.

## 12. Final Verdict

INCONCLUSIVE unless every claim above carries PASS evidence at E2 or higher.
