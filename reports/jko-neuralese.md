# NIRL Audit Report — jko-neuralese

## 1. Executive Summary

Repository `jko-neuralese` audited by NIRL (independent lab). Commit `d87c57ea4349` (2026-12-27T12:15:47Z), 42 files, license MIT, manifest SHA-256 `4c3f66f12a58526c…`. 3 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 8, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 6, '.rs': 5, '.html': 2, '.wasm': 1, '.tex': 2, '.py': 7, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `JKO-BRIDGE-TOP1` [INCONCLUSIVE] Cross-family embedding bridge Top-1 99.75% held-out (3 LLMs)
- `JKO-RELAY-30` [INCONCLUSIVE] 30-layer relay retains 33.33% identity
- `JKO-LEAKAGE` [CONFIRMED] Bridge output does not anonymize embeddings

## 7. Benchmark Results

- 51bd4091ed8f44b2 [E1/PASS] {'suite': 'jko_neuralese', 'evidence_level': 'E1_synthetic', 'real_embeddings_in_repo': False, 'note': 'No embedding/checkpoint artifacts in audited repo; synth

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
