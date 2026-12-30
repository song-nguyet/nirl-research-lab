# NIRL Audit Report — axiom-latentshark

## 1. Executive Summary

Repository `axiom-latentshark` audited by NIRL (independent lab). Commit `ec29a1bde223` (2026-12-27T11:00:56Z), 44 files, license MIT, manifest SHA-256 `5827adf3b72f94d2…`. 1 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: False, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 5, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.wasm': 2, '.html': 3, '.npcap': 3, '.png': 2, '.rs': 9, '.wgsl': 1, '.tex': 1, '.pf': 3, '.py': 4, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `AXIOM-RMT-FALSE-ALARM` [REJECTED] Marchenko-Pastur lambda_max detector: 0% alarm on isotropic H0 and 100% on planted rank-1 signal, but benign correlated/heavy-tailed traffic alarms at high rate

## 7. Benchmark Results

- d5c3f4733dcd400a [E1/FAIL] {'n': 400, 'p': 40, 'threshold_lambda_ratio': 1.15, 'trials_per_seed_per_class': 60, 'per_seed': [{'seed': 0, 'isotropic': 0.0, 'ar1_correlated': 1.0, 'heavy_ta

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
