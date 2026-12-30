# Scripts
- `worker.py` — read-only ledger-integrity worker (`--check` for healthchecks,
  `--interval N` loop). Used by the compose `worker` service / `make worker`.
- `check_docs.py` — docs validation (required files + relative .md links),
  run by the docs-validation workflow / `make docs-check`.
- `backup.sh` / `restore.sh` — evidence+reports+db backup helpers (see
  deployments/README.md). Backups never include the signing seed unless you
  pass `--with-seed` explicitly and store the archive encrypted offline.
