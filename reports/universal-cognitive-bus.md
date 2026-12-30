# NIRL Audit Report — universal-cognitive-bus

## 1. Executive Summary

Repository `universal-cognitive-bus` audited by NIRL (independent lab). Commit `8c3b787bcd6a` (2026-12-27T12:14:02Z), 32 files, license MIT, manifest SHA-256 `6c9657b8821ba42d…`. 1 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 6, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 3, '.rs': 4, '.html': 2, '.wasm': 1, '.tex': 3, '.py': 2, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `UCB-PRIVACY` [REJECTED] UCB rotation+noise protects token privacy from the cloud

## 7. Benchmark Results

- 7d990603e51f4bc5 [E1/PASS] {'per_seed': [{'gram_attack': {'identification_rate': 1.0, 'n_query': 64, 'random_baseline': 0.001953125}, 'noise_probe': {'sigma': 0.01, 'nearest_neighbour_ide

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
