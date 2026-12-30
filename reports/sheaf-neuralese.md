# NIRL Audit Report — sheaf-neuralese

## 1. Executive Summary

Repository `sheaf-neuralese` audited by NIRL (independent lab). Commit `641a9e5e77fb` (2026-12-29T11:40:50Z), 28 files, license MIT, manifest SHA-256 `09644cf2030d479e…`. 1 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 3, '.cff': 1, '.lock': 1, '.toml': 3, '.md': 1, '.png': 2, '.rs': 7, '.html': 2, '.wasm': 1, '.tex': 1, '.py': 1, '.c': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `SHEAF-HEYTING-729` [CONFIRMED] 3-chain Heyting identities hold exhaustively (729/729) and consistent local sections glue uniquely while overlap-inconsistent sections are rejected

## 7. Benchmark Results

- 5d45b3315ae44191 [E1/PASS] {'heyting': {'identities': 27, 'assignments_per_identity': 27, 'checks_total': 729, 'checks_passed': 729, 'per_identity_passed': {'meet_comm': 27, 'join_comm': 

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
