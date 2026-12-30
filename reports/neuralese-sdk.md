# NIRL Audit Report — neuralese-sdk

## 1. Executive Summary

Repository `neuralese-sdk` audited by NIRL (independent lab). Commit `2db3aa2d6871` (2026-12-30T08:13:50Z), 70 files, license MIT, manifest SHA-256 `cb3d758098766c46…`. 2 registered claims, 1 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 3, '(none)': 2, '.json': 7, '.cff': 1, '.lock': 1, '.toml': 4, '.md': 9, '.png': 2, '.rs': 13, '.html': 2, '.tex': 1, '.py': 25}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `SDK-CRYPTO-RFC` [CONFIRMED] NTP v0.4 crypto primitives match RFC 7748/8439/5869
- `SDK-AUTH-DEFAULT` [REJECTED] NTP v0.4 Python handshake is authenticated by default

## 7. Benchmark Results

- 758955b3d5764b17 [E1/PASS] {'rfc7748': {'vector1': 'c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552', 'alice_pub': '8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a9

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
