# NIRL Audit Report — yang-mills-rg-neuralese

## 1. Executive Summary

Repository `yang-mills-rg-neuralese` audited by NIRL (independent lab). Commit `909a28747163` (2026-12-29T11:41:08Z), 25 files, license MIT, manifest SHA-256 `85af6f2cc058680e…`. 1 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: False, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 3, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 2, '.rs': 4, '.html': 2, '.wasm': 1, '.tex': 1, '.py': 1, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `YM-RG-LOWPASS` [REJECTED] Block-spin RG averaging is a linear operator (linearity error ~1e-15) that suppresses high-k energy: a linear low-pass filter by construction, cosine 0.77 to best tuned Gaussian low-pass (different kernel shape)

## 7. Benchmark Results

- 27da8e3be3234fe6 [E1/FAIL] {'per_seed': [{'seed': 0, 'cosine_rg_vs_best_lowpass': 0.7772679119221803, 'best_sigma': 0.8, 'energy_retained_rg': 0.2626830423221881, 'spectrum_before': {'low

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
