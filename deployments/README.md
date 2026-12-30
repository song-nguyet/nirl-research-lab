# NIRL deployment & operations

Services (docker-compose.yml): `backend` (API :8000), `dashboard` (:8765),
`worker` (hourly read-only ledger verification), `db` (Postgres 16, for the
V2 backend; dashboard reads evidence files and does not need it), `sandbox`
(profile-gated, network-off, for untrusted audited code). All app services:
read-only rootfs, cap-drop ALL, no-new-privileges, CPU/RAM/pids limits,
healthchecks, evidence/reports mounted read-only (sandbox: read-write).
Ports bind 127.0.0.1 by default — expose via TLS reverse proxy only.

> Lab-VM limit: no Docker daemon on the build VM, so the compose file was
> validated by YAML parsing there; `docker compose config` + image build +
> container health smoke run in the docker-build CI workflow.

## Install
```sh
git clone https://github.com/song-nguyet/nirl-research-lab && cd nirl-research-lab
cp .env.example .env   # set NIRL_API_TOKEN + POSTGRES_PASSWORD (real secrets, never commit)
docker compose build
```
No-Docker install: [../docs/INSTALL-PC.md](../docs/INSTALL-PC.md).

## Start / stop / status / logs
```sh
docker compose up -d backend dashboard worker db
docker compose ps
docker compose logs -f dashboard worker
curl http://127.0.0.1:8765/healthz
docker compose down            # stop; volumes (evidence/reports/db) persist
docker compose --profile sandbox run --rm sandbox scan   # one-shot sandbox
```

## Upgrade
```sh
scripts/backup.sh
git pull
docker compose build
docker compose up -d
curl http://127.0.0.1:8765/healthz && python3 nirl.py ledger verify
```
Roll back by checking out the previous tag and rebuilding; evidence format is
append-only JSONL, so downgrades do not rewrite history.

## Backup / restore
```sh
scripts/backup.sh                       # evidence+reports+FINDINGS tar.gz (+pg_dump if db up)
scripts/restore.sh nirl-backup-YYYYMMDD-HHMMSS.tar.gz [--force]
python3 nirl.py ledger verify           # always verify after restore
```
Backups exclude the signing seed by design: back it up separately, encrypted,
offline. Anchor the ledger head hash (`/api/security`) outside this machine.

## Uninstall
```sh
docker compose down -v         # -v also deletes evidence/reports/db volumes: back up first
docker image rm nirl:2.0.0
rm .env                        # contains secrets
```
Without Docker: delete the venv and the clone; keep `evidence/` + signing-seed
backup if the audit trail must survive.
