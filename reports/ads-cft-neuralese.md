# NIRL Audit Report — ads-cft-neuralese

## 1. Executive Summary

Repository `ads-cft-neuralese` audited by NIRL (independent lab). Commit `1e70b7733c61` (2026-12-27T12:13:09Z), 26 files, license MIT, manifest SHA-256 `cb6a421938f01db5…`. 1 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 3, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 2, '.rs': 5, '.wasm': 1, '.html': 2, '.tex': 1, '.py': 1, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `ADS-MERA-ENERGY` [REJECTED] Haar/MERA-like hierarchical truncation energy retention vs DCT top-k and PCA/SVD at equal coefficient/storage budget

## 7. Benchmark Results

- af62ce37e5ab4905 [E1/FAIL] {'keep_frac_sweep_energy': {'0.01': {'haar_mera_like': {'n': 10, 'mean': 0.5061164075250509, 'std': 0.022692413324912356, 'ci95': [0.4898843607356433, 0.5223484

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
