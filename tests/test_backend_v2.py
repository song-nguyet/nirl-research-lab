"""NIRL V2 backend integration tests: API -> DB, auth, rate limit,
path traversal / invalid input, Alembic migration, backup/restore.

Run from repo root:
  ~/workspace/nirl/.venv/bin/python -m pytest tests/test_backend_v2.py -q
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from backend.api.main import create_app  # noqa: E402
from backend.auth.security import create_user, hash_token  # noqa: E402
from backend.database.backup import (  # noqa: E402
    backup_database, restore_database, verify_sqlite,
)
from backend.database.models import ALL_TABLES, AuditEvent, Base, User  # noqa: E402

TOKEN = "test-admin-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    db = tmp_path_factory.mktemp("nirl") / "test.db"
    return create_app(db_url=f"sqlite:///{db}", api_token=TOKEN)


@pytest.fixture(scope="module")
def client(app):
    return TestClient(app)


def _poll_status(client, exp_id, wanted, timeout=8.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = client.get(f"/api/v1/experiments/{exp_id}").json()["status"]
        if last in wanted:
            return last
        time.sleep(0.05)
    raise AssertionError(f"experiment {exp_id} stuck at {last!r}, wanted {wanted}")


# ------------------------------------------------------------------- basics
def test_health_and_openapi_spec_paths(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/api/v1/health", "/api/v1/repositories",
              "/api/v1/repositories/scan", "/api/v1/repositories/{repo_id}",
              "/api/v1/claims", "/api/v1/claims/{claim_id}",
              "/api/v1/experiments", "/api/v1/experiments/{experiment_id}",
              "/api/v1/experiments/{experiment_id}/run",
              "/api/v1/experiments/{experiment_id}/cancel",
              "/api/v1/benchmarks", "/api/v1/benchmarks/run",
              "/api/v1/evidence", "/api/v1/evidence/verify",
              "/api/v1/evidence/{experiment_id}",
              "/api/v1/reports", "/api/v1/reports/generate",
              "/api/v1/reports/{report_id}",
              "/api/v1/system/status", "/api/v1/system/resources"):
        assert p in paths, p


def test_models_define_exactly_20_tables():
    assert sorted(Base.metadata.tables) == sorted(ALL_TABLES)
    assert len(ALL_TABLES) == 20


def test_seeded_real_evidence_data(client):
    if not (REPO_ROOT / "evidence" / "claims.json").is_file():
        pytest.skip("evidence/claims.json not present")
    repos = client.get("/api/v1/repositories").json()
    claims = client.get("/api/v1/claims").json()
    evidence = client.get("/api/v1/evidence").json()
    assert repos["total"] >= 1 and claims["total"] >= 1
    assert evidence["total"] >= 1
    first_claim = claims["items"][0]["claim_id"]
    got = client.get(f"/api/v1/claims/{first_claim}")
    assert got.status_code == 200 and got.json()["claim_id"] == first_claim
    status = client.get("/api/v1/system/status").json()
    assert status["tables"] == 20 and status["counts"]["claims"] == claims["total"]


def test_system_resources(client):
    r = client.get("/api/v1/system/resources")
    assert r.status_code == 200
    body = r.json()
    assert body["python"] and body["cpu_count"]


# -------------------------------------------------------------- repositories
def test_repository_create_get_duplicate(client):
    r = client.post("/api/v1/repositories", headers=AUTH,
                    json={"name": "test-repo-v2", "description": "integration"})
    assert r.status_code == 201, r.text
    repo_id = r.json()["id"]
    assert client.get(f"/api/v1/repositories/{repo_id}").json()["name"] == "test-repo-v2"
    assert client.get("/api/v1/repositories/test-repo-v2").status_code == 200
    dup = client.post("/api/v1/repositories", headers=AUTH,
                      json={"name": "test-repo-v2"})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "conflict"
    missing = client.get("/api/v1/repositories/999999")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_repository_scan_reseed_and_local_path(client):
    r = client.post("/api/v1/repositories/scan", headers=AUTH, json={})
    assert r.status_code == 200 and r.json()["total_repositories"] >= 1
    r = client.post("/api/v1/repositories/scan", headers=AUTH,
                    json={"path": "backend/database"})
    assert r.status_code == 200, r.text
    assert r.json()["file_count"] >= 3 and len(r.json()["manifest_hash"]) == 64


def test_path_traversal_rejected(client):
    for bad in ("../etc", "../../etc/passwd", "/etc", "backend/../../etc"):
        r = client.post("/api/v1/repositories/scan", headers=AUTH, json={"path": bad})
        assert r.status_code == 400, (bad, r.text)
        assert r.json()["error"]["code"] == "invalid_path"
    r = client.post("/api/v1/evidence/verify", headers=AUTH,
                    json={"path": "../../../etc/passwd"})
    assert r.status_code == 400


# -------------------------------------------------------------------- claims
def test_claim_create_and_get(client):
    payload = {"claim_id": "TEST-CLAIM-V2", "description": "backend works",
               "evidence_level": "E1", "verdict": "CONFIRMED"}
    r = client.post("/api/v1/claims", headers=AUTH, json=payload)
    assert r.status_code == 201, r.text
    got = client.get("/api/v1/claims/TEST-CLAIM-V2").json()
    assert got["description"] == "backend works" and got["evidence_level"] == "E1"
    assert client.post("/api/v1/claims", headers=AUTH, json=payload).status_code == 409


def test_invalid_input_structured_422(client):
    cases = [
        ("/api/v1/repositories", {"name": "../../etc/passwd"}),
        ("/api/v1/repositories", {"name": "ok-name", "url": "javascript:alert(1)"}),
        ("/api/v1/claims", {"claim_id": "bad id!", "description": "x"}),
        ("/api/v1/claims", {"claim_id": "OK-1", "description": "x",
                            "evidence_level": "E9"}),
        ("/api/v1/experiments", {"name": "../escape"}),
        ("/api/v1/experiments", {"name": "x", "timeout_seconds": -1}),
        ("/api/v1/benchmarks/run", {"name": "x", "iterations": 0}),
    ]
    for path, payload in cases:
        r = client.post(path, headers=AUTH, json=payload)
        assert r.status_code == 422, (path, payload, r.text)
        assert r.json()["error"]["code"] == "validation_error"


# --------------------------------------------------------------- experiments
def test_experiment_run_completes_and_writes_evidence(client):
    r = client.post("/api/v1/experiments", headers=AUTH, json={
        "name": "exp-complete", "random_seed": 7,
        "config": {"duration_seconds": 0.05}, "timeout_seconds": 10})
    assert r.status_code == 201, r.text
    exp = r.json()
    assert exp["status"] == "pending" and exp["external_id"]
    r = client.post(f"/api/v1/experiments/{exp['id']}/run", headers=AUTH)
    assert r.status_code == 202
    assert _poll_status(client, exp["id"], {"completed"}) == "completed"
    done = client.get(f"/api/v1/experiments/{exp['id']}").json()
    assert done["result"]["digest"]
    ev = client.get(f"/api/v1/evidence/{exp['external_id']}")
    assert ev.status_code == 200 and ev.json()["total"] >= 1
    listing = client.get("/api/v1/experiments").json()
    assert listing["total"] >= 1


def test_experiment_cancel(client):
    r = client.post("/api/v1/experiments", headers=AUTH, json={
        "name": "exp-cancel", "config": {"duration_seconds": 30},
        "timeout_seconds": 60})
    exp_id = r.json()["id"]
    assert client.post(f"/api/v1/experiments/{exp_id}/run",
                       headers=AUTH).status_code == 202
    _poll_status(client, exp_id, {"running", "queued"})
    time.sleep(0.2)
    r = client.post(f"/api/v1/experiments/{exp_id}/cancel", headers=AUTH)
    assert r.status_code == 200 and r.json()["cancel_signalled"] is True
    assert _poll_status(client, exp_id, {"cancelled"}) == "cancelled"


def test_experiment_timeout(client):
    r = client.post("/api/v1/experiments", headers=AUTH, json={
        "name": "exp-timeout", "config": {"duration_seconds": 30},
        "timeout_seconds": 0.3})
    exp_id = r.json()["id"]
    client.post(f"/api/v1/experiments/{exp_id}/run", headers=AUTH)
    assert _poll_status(client, exp_id, {"timeout"}) == "timeout"


# ----------------------------------------------------- benchmarks/evidence
def test_benchmark_run(client):
    assert client.get("/api/v1/benchmarks").json()["total"] >= 1
    r = client.post("/api/v1/benchmarks/run", headers=AUTH,
                    json={"name": "test-sha256", "iterations": 500})
    assert r.status_code == 201, r.text
    assert r.json()["result"]["metrics"]["iterations"] == 500
    assert r.json()["result"]["status"] == "PASS"


def test_evidence_verify_real_ledger(client):
    if not (REPO_ROOT / "evidence" / "ledger" / "ledger.jsonl").is_file():
        pytest.skip("ledger not present")
    r = client.post("/api/v1/evidence/verify", headers=AUTH, json={})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["valid"] is True and body["records"] >= 1 and body["errors"] == []


def test_report_generate_and_get(client):
    r = client.post("/api/v1/reports/generate", headers=AUTH,
                    json={"title": "Test Report V2"})
    assert r.status_code == 201, r.text
    report = r.json()
    assert "Test Report V2" in report["content_markdown"]
    assert report["summary"]["claims"] >= 1
    got = client.get(f"/api/v1/reports/{report['id']}").json()
    assert got["title"] == "Test Report V2"
    assert client.get("/api/v1/reports").json()["total"] >= 1
    assert client.get("/api/v1/reports/999999").status_code == 404


# ---------------------------------------------------------------------- auth
def test_post_requires_auth_401(client):
    for headers in ({}, {"Authorization": "Bearer wrong-token"},
                    {"Authorization": "Token abc"}):
        r = client.post("/api/v1/claims", headers=headers,
                        json={"claim_id": "NOAUTH-1", "description": "x"})
        assert r.status_code == 401, r.text
        assert r.json()["error"]["code"] == "unauthorized"
    # GET stays public
    assert client.get("/api/v1/claims").status_code == 200


def test_db_user_roles_readonly_403_reviewer_ok(app, client):
    factory = app.state.session_factory
    with factory() as session:
        _, ro_token = create_user(session, "ro-user", "readonly")
        _, rev_token = create_user(session, "rev-user", "reviewer")
        stored = session.scalar(select(User).where(User.username == "ro-user"))
        assert stored.token_hash == hash_token(ro_token)
        assert stored.token_hash != ro_token  # plaintext never stored
    r = client.post("/api/v1/claims",
                    headers={"Authorization": f"Bearer {ro_token}"},
                    json={"claim_id": "RO-1", "description": "x"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    r = client.post("/api/v1/claims",
                    headers={"Authorization": f"Bearer {rev_token}"},
                    json={"claim_id": "REV-1", "description": "reviewer can write"})
    assert r.status_code == 201, r.text


def test_audit_events_written(app, client):
    client.post("/api/v1/benchmarks/run", headers=AUTH,
                json={"name": "audit-probe", "iterations": 10})
    with app.state.session_factory() as session:
        events = session.scalars(select(AuditEvent).where(
            AuditEvent.path == "/api/v1/benchmarks/run")).all()
    assert events and events[-1].actor == "env-admin"
    assert events[-1].status_code == 201


def test_rate_limit_429(tmp_path):
    limited = TestClient(create_app(
        db_url=f"sqlite:///{tmp_path}/rl.db", api_token=TOKEN,
        rate_limit_per_minute=3, seed=False))
    codes = [limited.get("/api/v1/health").status_code for _ in range(4)]
    assert codes[:3] == [200, 200, 200]
    assert codes[3] == 429
    body = limited.get("/api/v1/health").json()
    assert body["error"]["code"] == "rate_limited"


# ------------------------------------------------------- migration / backup
def test_alembic_migration_creates_all_tables(tmp_path):
    db = tmp_path / "migrated.db"
    env = {**os.environ, "NIRL_DATABASE_URL": f"sqlite:///{db}"}
    alembic_bin = Path(sys.executable).parent / "alembic"
    cmd = [str(alembic_bin)] if alembic_bin.exists() else [sys.executable, "-m", "alembic"]
    proc = subprocess.run([*cmd, "upgrade", "head"], cwd=REPO_ROOT, env=env,
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    conn = sqlite3.connect(db)
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert set(ALL_TABLES) <= tables
    # downgrade removes them again
    proc = subprocess.run([*cmd, "downgrade", "base"], cwd=REPO_ROOT, env=env,
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    conn = sqlite3.connect(db)
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert not (set(ALL_TABLES) & tables)


def test_backup_and_restore_roundtrip(app, tmp_path):
    source_url = app.state.database_url
    backup = tmp_path / "backup.db"
    result = backup_database(source_url, backup)
    assert result["ok"] and set(ALL_TABLES) <= set(result["tables"])
    assert verify_sqlite(backup)["ok"]

    restored_url = f"sqlite:///{tmp_path}/restored.db"
    out = restore_database(backup, restored_url)
    assert out["ok"]
    conn = sqlite3.connect(tmp_path / "restored.db")
    claims = conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
    conn.close()
    assert claims >= 1  # seeded data survived the roundtrip
    with pytest.raises(FileExistsError):
        restore_database(backup, restored_url)  # overwrite guard
    with pytest.raises(ValueError):
        backup_database("postgresql://localhost/nirl", tmp_path / "x.db")
