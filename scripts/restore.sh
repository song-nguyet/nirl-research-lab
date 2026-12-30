#!/bin/sh
# Restore a backup made by scripts/backup.sh. Refuses to overwrite a
# non-empty evidence/ unless --force is given. Verify ledger afterwards.
set -eu
cd "$(dirname "$0")/.."
ARCHIVE="${1:?usage: restore.sh <backup.tar.gz> [--force]}"
if [ -s evidence/ledger/ledger.jsonl ] && [ "${2:-}" != "--force" ]; then
  echo "evidence/ledger/ledger.jsonl exists; pass --force to overwrite"; exit 1
fi
tar -xzf "$ARCHIVE"
echo "Restored. Now verify: python nirl.py ledger verify"
