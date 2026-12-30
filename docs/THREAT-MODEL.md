# NIRL threat model (V2 update)

Canonical short version: `security/THREAT-MODEL.md`. This document extends it
for the V2 dashboard/API/Android/CI-CD/deployment surface.

## Assets
Evidence-ledger integrity; lab signing seed; audited-repo integrity
(read-only); reviewer machines; dashboard API token; Android client token;
CI/release artifacts; database contents.

## Adversaries & threats
| Threat | Surface | Controls |
|---|---|---|
| Malicious audited code executes during scan/bench | sandbox, worker | Docker sandbox network-off, read-only rootfs, cap-drop ALL, no-new-privileges, CPU/RAM/pids limits, rlimits+timeouts, credential env-stripping, no SSH/GitHub tokens mounted |
| Ledger tampering / full rewrite | evidence/ | Ed25519-signed hash chain + independently anchored head hash; worker verifies periodically (read-only); backups exclude seed |
| Signing-seed theft | host, image, backups | Seed never in image (Dockerfile deletes it), never in git/backups by default, never on phone; dashboard shows presence boolean only |
| Dashboard/API abuse | network | Localhost bind by default; `NIRL_API_TOKEN` bearer (constant-time compare) for /api + downloads; TLS reverse proxy required beyond LAN; HTML views not token-gated (documented) |
| Token theft on phone | Android | AES-256-GCM under non-exportable AndroidKeyStore key; allowBackup=false; HTTPS enforced (loopback-only HTTP exception) |
| Path traversal via report download | /reports/{name} | Bare-filename + .md check, tested |
| XSS via evidence/findings text | dashboard HTML | All interpolated values HTML-escaped |
| Supply-chain compromise | deps, CI actions, base images | Pinned dep versions in Dockerfile/CI, pinned action versions, least-privilege `contents: read` workflow permissions, bandit + pip-audit workflows, weekly scheduled scans |
| Resource exhaustion | dashboard/worker/db | Compose mem/cpu/pids limits, healthchecks, read-only containers + tmpfs |
| Secret leakage via settings/export | API | Settings/security return booleans only; exports contain evidence data only |

## Known limits (honest)
- SHA-256 chaining alone does not stop a full-ledger rewrite — signatures +
  external head-hash anchoring + independent backups are required.
- Pure-Python crypto in audited-code reimplementations is correctness-only,
  not constant-time (finding F-03 class); do not reuse for production secrets.
- Plotly chart JS loads from CDN in the browser (data tables/APIs work offline).
- Debug-signed APK is for sideload testing, not store distribution; not yet
  tested on a physical device.
- Action pins are version tags, not commit SHAs; pin SHAs before a public
  release if supply-chain policy requires it.
- Docker availability depends on the host; compose file is YAML-validated on
  the lab VM (no Docker daemon there), container smoke runs in CI.
