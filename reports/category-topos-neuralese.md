# NIRL Audit Report — category-topos-neuralese

## 1. Executive Summary

Repository `category-topos-neuralese` audited by NIRL (independent lab). Commit `0f7b36e5ef3e` (2026-12-29T11:41:14Z), 24 files, license MIT, manifest SHA-256 `e9ac1ae471856c3b…`. 1 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: False, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 3, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 2, '.rs': 4, '.html': 2, '.wasm': 1, '.tex': 1, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `TOPOS-HEYTING-OMEGA` [CONFIRMED] Omega characteristic maps pull back top; excluded middle and double-negation fail exactly at 1/2 (intuitionistic); exponential adjunction cardinalities match

## 7. Benchmark Results

- 40c4f37e7bdf4198 [E1/PASS] {'omega': [0.0, 0.5, 1.0], 'characteristic_maps_checked': 27, 'pullback_ok': 27, 'excluded_middle_failures': [0.5], 'double_negation_failures': [0.5], 'currying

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
