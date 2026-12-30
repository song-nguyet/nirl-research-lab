#!/bin/sh
# Backup evidence/, reports/, FINDINGS.md (+ pg_dump if compose db is up).
set -eu
cd "$(dirname "$0")/.."
OUT="${1:-nirl-backup-$(date +%Y%m%d-%H%M%S).tar.gz}"
tar --exclude='evidence/ledger/signing_seed.hex' \
    -czf "$OUT" evidence reports FINDINGS.md
if command -v docker >/dev/null 2>&1 && docker compose ps db >/dev/null 2>&1; then
  docker compose exec -T db pg_dump -U "${POSTGRES_USER:-nirl}" "${POSTGRES_DB:-nirl}" \
    > "${OUT%.tar.gz}.sql" || echo "pg_dump skipped (db not running)"
fi
sha256sum "$OUT"
echo "Signing seed NOT included. Back it up separately, encrypted, offline."
