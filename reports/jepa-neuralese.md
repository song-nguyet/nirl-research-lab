# NIRL Audit Report — jepa-neuralese

## 1. Executive Summary

Repository `jepa-neuralese` audited by NIRL (independent lab). Commit `48c427101d10` (2026-12-30T08:09:40Z), 76 files, license MIT, manifest SHA-256 `81fb4171f0373454…`. 2 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 5, '.md': 13, '.cff': 1, '.lock': 1, '.toml': 6, '.png': 5, '.rs': 29, '.html': 2, '.wasm': 1, '.tex': 2, '.py': 6, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `JEPA-SJ1-SJ3` [CONFIRMED] SJ-1 whitened predictor singular values = canonical correlations; SJ-3 predictor=EDMD/Koopman rel err ~0.002
- `JEPA-SJ5-PLANNING` [INCONCLUSIVE] SJ-5 spectral planner beats MLP-MPC at long horizon

## 7. Benchmark Results

- d3243a677a974b16 [E1/PASS] {'suite': 'jepa_neuralese independent benchmark (NIRL Phase 2)', 'evidence_level': 'E1 synthetic, independent numpy reimplementation; original Rust code not exe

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
