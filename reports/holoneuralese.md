# NIRL Audit Report — holoneuralese

## 1. Executive Summary

Repository `holoneuralese` audited by NIRL (independent lab). Commit `b405d9e8101e` (2026-12-30T08:19:11Z), 186 files, license MIT, manifest SHA-256 `b873ce4391cb8209…`. 2 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 3, '(none)': 2, '.json': 3, '.cff': 1, '.md': 25, '.png': 2, '.py': 99, '.jsonl': 42, '.cpp': 1, '.html': 2, '.tex': 1, '.toml': 2, '.lock': 1, '.rs': 2}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `HOLO-CAPACITY` [CONFIRMED] HoloNeuralese capsule Top-1 >=95% near K=d/21 (d=1024,K=48)
- `HOLO-STEGO-FIREWALL` [REJECTED] Stego firewall blocks hidden channels

## 7. Benchmark Results

- d67097eed08f4bf8 [E1/PASS] {'inversion': {'cosine_recovered_vs_b': 0.6948382342859247}, 'binding_unbinding': {'mean_cosine': 0.3373489397791247, 'min_cosine': 0.2860555856041487}, 'capaci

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
