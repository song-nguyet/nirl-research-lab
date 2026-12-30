# NIRL Audit Report — neuralese-stego-sspj

## 1. Executive Summary

Repository `neuralese-stego-sspj` audited by NIRL (independent lab). Commit `ef11621540e9` (2026-12-27T12:15:20Z), 50 files, license MIT, manifest SHA-256 `2d46e1e28c9dda15…`. 2 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 2, '(none)': 2, '.json': 6, '.cff': 1, '.md': 1, '.png': 2, '.py': 15, '.npcap': 8, '.html': 2, '.ipynb': 1, '.tex': 7, '.bib': 1, '.toml': 1, '.sh': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `STEGO-SSPJ-CORE` [CONFIRMED] STMS hides 16 bits/packet at 100% secret acc; SSPJ hard clamp -> chance/0 bits, soft gamma=0.2 -> ~62%/0.7 bits
- `STEGO-STEALTH-UTILITY` [REJECTED] STMS invisible to monitor; SSPJ utility 97.8% generally

## 7. Benchmark Results

- 330803ba65fe4077 [E1/PASS] {'suite': 'stego_firewall independent analytic reconstruction', 'config': {'d': 64, 'vocab': 256, 'r': 16, 'k_bits': 16, 'power': 1.65, 'n_train': 2000, 'n_test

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
