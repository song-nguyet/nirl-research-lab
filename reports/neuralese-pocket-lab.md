# NIRL Audit Report — neuralese-pocket-lab

## 1. Executive Summary

Repository `neuralese-pocket-lab` audited by NIRL (independent lab). Commit `7f83fa4a4f0d` (2026-12-30T06:24:59Z), 32 files, license MIT, manifest SHA-256 `2dbfb52bf8152688…`. 2 registered claims, 2 evidence records.

## 2. Architecture Review

See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).

## 3. Source Code Review

README: True, tests present: True, CI: True, extensions: {'.yml': 1, '(none)': 2, '.json': 3, '.cff': 1, '.md': 2, '.gradle': 3, '.xml': 2, '.mjs': 4, '.html': 5, '.css': 1, '.js': 4, '.kt': 1, '.png': 1, '.properties': 1, '.py': 1}.

## 4. Mathematical Review

See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.

## 5. Security Review

See FINDINGS.md and security audit module output.

## 6. Scientific Claims

- `POCKET-RFC-VECTORS` [CONFIRMED] RFC 7748/8439/5869 vectors pass and every single-bit flip in ciphertext+tag is rejected (400/400), via NIRL independent RFC reimplementation
- `POCKET-APK-DEVICE` [NOT_RUN] APK/device claims cannot be verified without running the original app on a device, which this task forbids outside a sandbox

## 7. Benchmark Results

- 730e137c751e4b88 [E1/PASS] {'rfc_vectors': {'rfc7748_x25519': {'vector1': 'c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552', 'alice_pub': '8520f0098930a754748b7ddcb43ef75
- e2afbb24c63c4a98 [E0/NOT_RUN] {'rfc_vectors': {'rfc7748_x25519': {'vector1': 'c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552', 'alice_pub': '8520f0098930a754748b7ddcb43ef75

## 8. Reproduction Results

Author-run results are never labelled independent reproduction (spec rule). E4 requires a third party.

## 9. Evidence Ledger

2 records in evidence/ledger/ledger.jsonl (hash-chained, Ed25519-signed).

## 10. Limitations

Round-1 audit; see audits/ file for this repository. Failed results are preserved, never deleted.

## 11. Recommendations

See FINDINGS.md severity table; fix Critical/High findings before private-data use.

## 12. Final Verdict

INCONCLUSIVE unless every claim above carries PASS evidence at E2 or higher.
