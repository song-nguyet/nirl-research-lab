# NIRL Audit Report — quantum-fisher-neuralese

## 1. Executive Summary

Repository `quantum-fisher-neuralese` audited by NIRL (independent lab). Commit `f52f5b157cc3` (2026-12-29T11:40:57Z), 25 files, license MIT, manifest SHA-256 `d3e04846d83b2c31…`. 2 registered claims, 2 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: False, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 3, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 2, '.rs': 4, '.html': 2, '.wasm': 1, '.tex': 1, '.py': 1, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `QFI-FORMULA` [CONFIRMED] QFI F(theta)=gamma^2 for dephased phase encoding; pure state F=1; analytic matches Bures-metric numeric
- `QFI-GAIN-ARTIFACT` [REJECTED] Gain F(1)/F(gamma)=1/gamma^2 diverges as gamma->0, so any finite huge gain (e.g. 5.6e15x) is set by the chosen numerical floor, not physics

## 7. Benchmark Results

- acec3284e32d48bd [E1/PASS] {'grid': {'thetas': 25, 'gammas': [0.0, 0.3, 0.7, 1.0]}, 'per_gamma': [{'gamma': 0.0, 'qfi_at_pi_over_4': 0.0, 'max_abs_err_vs_bures': 0.0}, {'gamma': 0.3, 'qfi
- 28d19c920fe74dcd [E1/FAIL] {'grid': {'thetas': 25, 'gammas': [0.0, 0.3, 0.7, 1.0]}, 'per_gamma': [{'gamma': 0.0, 'qfi_at_pi_over_4': 0.0, 'max_abs_err_vs_bures': 0.0}, {'gamma': 0.3, 'qfi

## 8. Reproduction Results

Author-run results are never labelled independent reproduction (spec rule). E4 requires a third party.

## 9. Evidence Ledger

2 records in evidence/ledger/ledger.jsonl (hash-chained, Ed25519-signed).

## 10. Limitations

Round-1 audit; see audits/ file for this repository. Failed results are preserved, never deleted.

## 11. Recommendations

See FINDINGS.md severity table; fix Critical/High findings before private-data use.

## 12. Final Verdict

INCONCLUSIVE unless every claim above carries PASS evidence at E2 or higher.
