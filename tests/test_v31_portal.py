"""NIRL v3.1 worker-C tests: control plane, security lab, cross-lab review,
reproduction bundles, evidence engine/portal, reporting, section-17 API.
Real data: evidence/claims.json + ledger (read-only; ledger never appended).
"""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nirl.conflict_registry import ConflictDeclaration, ConflictRegistry
from nirl.control_plane import ControlPlane
from nirl.cross_lab_reviewer import (CrossLabReviewer, Review, ReviewLayer,
                                     ReviewRejected, ReviewerDeclaration)
from nirl.evidence_engine import (export_package, import_package, load_claims,
                                  load_ledger, make_checkpoint, signed_manifest,
                                  verify_chain, verify_checkpoint,
                                  verify_signed_manifest)
from nirl.evidence_portal import SECTIONS, EvidencePortal, PublicEvidencePortal
from nirl.reporting_engine import report_json, report_markdown
from nirl.reproduction_manager import (create_bundle, extract_bundle,
                                       validate_result_submission, verify_bundle)
from nirl.security_lab import (AuditLog, BackupManager, DependencyScanner,
                               PathGuard, PathTraversalError, SandboxPolicy,
                               assert_no_credential_leak, authorize, fuzz_callable,
                               scan_secrets, scrub_env)

ROOT = Path(__file__).resolve().parents[1]
SEED = bytes(range(32))  # test-only seed, not the lab key


def declaration(identity="ext-reviewer-1", **kw):
    base = dict(identity=identity, expertise="cryptography",
                affiliations=["Independent Lab"], financial_interests=[],
                conflicts=[], scope="claim X", methodology="clean-room rerun")
    base.update(kw)
    return ReviewerDeclaration(**base)


# ------------------------------------------------------------------ security
def test_credential_not_in_scrubbed_env(monkeypatch):
    monkeypatch.setenv("NIRL_API_TOKEN", "super-secret-value-123")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "another-secret-456")
    env = scrub_env(extra_allow={"NIRL_API_TOKEN"})  # even if caller asks
    assert "NIRL_API_TOKEN" not in env and "AWS_SECRET_ACCESS_KEY" not in env
    assert_no_credential_leak(env, ["super-secret-value-123", "another-secret-456"])
    with pytest.raises(PermissionError):
        assert_no_credential_leak({"X": "super-secret-value-123"},
                                  ["super-secret-value-123"])


def test_sandbox_fail_closed_without_docker(monkeypatch):
    policy = SandboxPolicy()
    monkeypatch.setattr(policy, "docker_available",
                        lambda: (False, "docker CLI not found (test)"))
    decision = policy.check_can_run_untrusted()
    assert decision["decision"] == "NOT_RUN" and decision["fail_closed"] is True


def test_path_traversal_blocked(tmp_path):
    guard = PathGuard(tmp_path)
    assert guard.resolve_within("a/b.txt") == (tmp_path / "a/b.txt").resolve()
    for bad in ("../escape.txt", "../../etc/passwd", "/etc/passwd"):
        with pytest.raises(PathTraversalError):
            guard.resolve_within(bad)
    link = tmp_path / "link"
    link.symlink_to("/etc")
    with pytest.raises(PathTraversalError):
        guard.resolve_within("link/passwd")


def test_secret_and_dependency_scanning():
    findings = scan_secrets("key = 'ghp_" + "A" * 30 + "'")
    assert findings and "A" * 30 not in json.dumps(findings)  # value not echoed
    deps = DependencyScanner().scan_requirements(
        "fastapi==0.170.5\nrequests>=2\npkg @ http://example.com/pkg.tgz\n")
    issues = {d["issue"] for d in deps}
    assert "unpinned_version" in issues and "insecure_source" in issues


def test_fuzzing_interface_and_audit_and_backup(tmp_path):
    def fragile(data: bytes):
        if b"\xff\xff" in data:
            raise ValueError("boom")
    result = fuzz_callable(fragile, [b"\xff\x00"], iterations=100, rng_seed=1)
    assert result["iterations"] == 100  # crashes recorded, not hidden

    log = AuditLog(tmp_path / "audit.jsonl")
    log.append("alice", "claim.register", {"token": "Bearer " + "x" * 30})
    log.append("bob", "review.submit", {})
    assert log.verify() == {"valid": True, "entries": 2}
    assert "x" * 30 not in (tmp_path / "audit.jsonl").read_text()

    src = tmp_path / "src"; src.mkdir()
    (src / "a.txt").write_text("hello")
    mgr = BackupManager()
    mgr.backup(src, tmp_path / "b.tgz")
    out = mgr.restore(tmp_path / "b.tgz", tmp_path / "restored")
    assert out["verified"] and (tmp_path / "restored/a.txt").read_text() == "hello"
    assert authorize("public", "read_public")
    assert not authorize("public", "manage_keys")


# --------------------------------------------------------------- cross-lab E4
def test_self_certification_e4_blocked():
    registry = ConflictRegistry()
    registry.declare(ConflictDeclaration(person_id="author-1"))
    reviewer = CrossLabReviewer(registry)
    with pytest.raises(ReviewRejected, match="self-certification"):
        reviewer.submit(Review(
            claim_id="X", layer=ReviewLayer.INDEPENDENT_REPRODUCTION,
            reviewer_id="author-1", author_ids=["author-1"], verdict="CONFIRMED",
            evidence_level_requested="E4", declaration=declaration("author-1")))


def test_e4_requires_independent_layer_declaration_and_no_conflict():
    registry = ConflictRegistry()
    reviewer = CrossLabReviewer(registry)
    base = dict(claim_id="X", reviewer_id="ext-reviewer-1",
                author_ids=["author-1"], verdict="CONFIRMED",
                evidence_level_requested="E4", declaration=declaration())
    with pytest.raises(ReviewRejected):  # wrong layer
        reviewer.submit(Review(layer=ReviewLayer.CROSS_LAB, **base))
    with pytest.raises(ReviewRejected, match="COI declaration"):  # none on file
        reviewer.submit(Review(layer=ReviewLayer.INDEPENDENT_REPRODUCTION, **base))
    registry.declare(ConflictDeclaration(
        person_id="ext-reviewer-1", affiliations=["Independent Lab"],
        financial_interests=["shares in author org"]))
    with pytest.raises(ReviewRejected, match="conflict"):
        reviewer.submit(Review(layer=ReviewLayer.INDEPENDENT_REPRODUCTION, **base))

    clean = ConflictRegistry()
    clean.declare(ConflictDeclaration(person_id="ext-reviewer-1",
                                      affiliations=["Independent Lab"]))
    record = CrossLabReviewer(clean).submit(
        Review(layer=ReviewLayer.INDEPENDENT_REPRODUCTION, **base))
    assert record["evidence_level_granted"] == "E4"


def test_declaration_must_be_complete_and_layer_caps_level():
    reviewer = CrossLabReviewer(ConflictRegistry())
    with pytest.raises(ReviewRejected, match="incomplete"):
        reviewer.submit(Review(
            claim_id="X", layer=ReviewLayer.INTERNAL, reviewer_id="r1",
            author_ids=["a1"], verdict="CONFIRMED", evidence_level_requested="E2",
            declaration=ReviewerDeclaration(identity="r1")))  # fields missing
    with pytest.raises(ReviewRejected, match="at most E1"):
        reviewer.submit(Review(
            claim_id="X", layer=ReviewLayer.AUTOMATED, reviewer_id="bot",
            author_ids=["a1"], verdict="CONFIRMED", evidence_level_requested="E3",
            declaration=declaration("bot")))


# -------------------------------------------------------------- control plane
def test_control_plane_workflow_and_scheduler():
    registry = ConflictRegistry()
    registry.declare(ConflictDeclaration(person_id="ext-reviewer-1"))
    cp = ControlPlane(reviewer=CrossLabReviewer(registry))
    project = cp.create_project("demo"); project.transition("active")
    wf = cp.register_claim("DEMO-1", project.id)
    wf.transition("preregistered"); wf.transition("testing")
    cp.schedule_experiment("DEMO-1", "run low", priority=9)
    cp.schedule_experiment("DEMO-1", "run high", priority=1)
    job = cp.run_next(lambda j: {"status": "PASS"})
    assert job.command == "run high" and job.state == "passed"  # priority order
    failed = cp.run_next(lambda j: (_ for _ in ()).throw(RuntimeError("nope")))
    assert failed.state == "not_run"  # exception never becomes PASS
    wf.transition("under_review")
    cp.submit_review(Review(
        claim_id="DEMO-1", layer=ReviewLayer.INDEPENDENT_REPRODUCTION,
        reviewer_id="ext-reviewer-1", author_ids=["author-1"],
        verdict="CONFIRMED", evidence_level_requested="E4",
        declaration=declaration()))
    assert wf.state == "confirmed"
    with pytest.raises(ValueError):
        wf.transition("testing")  # illegal transition


# --------------------------------------------------------------- reproduction
def test_reproduction_bundle_clean_dir_roundtrip(tmp_path):
    bundle = tmp_path / "bundle.zip"
    manifest = create_bundle(bundle, "HOLO-CAPACITY",
                             {"run.py": "print('reproduce')\n",
                              "data/expected.json": '{"top1": 0.949}'},
                             instructions="Run: python run.py",
                             metadata={"source": "test"})
    assert manifest["claim_id"] == "HOLO-CAPACITY"
    check = verify_bundle(bundle)
    assert check["valid"] and check["files_checked"] >= 5
    clean = tmp_path / "clean-room"
    extracted = extract_bundle(bundle, clean)
    assert extracted["valid"]
    assert (clean / "INSTRUCTIONS.md").exists()
    assert "Financial interests" in (clean / "REVIEWER-TEMPLATE.md").read_text()
    assert json.loads((clean / "manifest.json").read_text())["manifest_hash"] \
        == manifest["manifest_hash"]
    # tamper detection
    import zipfile
    with zipfile.ZipFile(bundle, "a") as zf:
        zf.writestr("run.py", "print('tampered')")
    assert not verify_bundle(bundle)["valid"]
    with pytest.raises(ValueError):  # secret payload refused
        create_bundle(tmp_path / "bad.zip", "X",
                      {"k.txt": "ghp_" + "B" * 30}, "instructions")
    assert validate_result_submission({
        "claim_id": "X", "reviewer_id": "r", "verdict": "CONFIRMED",
        "environment": {}, "raw_result": {},
        "declaration": {f: "x" for f in
                        ("identity", "expertise", "affiliations",
                         "financial_interests", "conflicts", "scope",
                         "methodology")}})["valid"]


# ----------------------------------------------------- evidence engine/portal
def test_evidence_engine_signed_manifest_checkpoint_export(tmp_path):
    claims, ledger = load_claims(ROOT), load_ledger(ROOT)
    assert len(claims) >= 1 and len(ledger) >= 1  # real v3.0 data
    assert verify_chain(ledger)["valid"]
    manifest = signed_manifest({"a.txt": b"hello"}, signing_seed=SEED)
    assert verify_signed_manifest(manifest, {"a.txt": b"hello"})["valid"]
    assert not verify_signed_manifest(manifest, {"a.txt": b"tampered"})["valid"]
    cp = make_checkpoint(ledger, signing_seed=SEED)
    assert verify_checkpoint(cp, ledger)["valid"]
    assert not verify_checkpoint(cp, ledger[:-1])["valid"]
    dest = tmp_path / "export.json"
    summary = export_package(dest, root=ROOT, signing_seed=SEED)
    assert summary["chain_valid"] and summary["ledger_records"] == len(ledger)
    assert import_package(dest)["valid"]


def test_portal_renders_real_data_without_leaking_secrets():
    portal = PublicEvidencePortal(root=ROOT)
    summary = portal.summary()
    assert summary["claims"] == len(load_claims(ROOT))
    assert summary["ledger_records"] == len(load_ledger(ROOT))
    assert summary["chain_valid"] is True
    for section in SECTIONS:
        html = portal.render_html(section, role="lab_admin")  # pinned public
        assert "NIRL Evidence Portal" in html
    dirty = EvidencePortal(claims=[{"claim_id": "X", "status": "CONFIRMED",
                                    "notes": "private note",
                                    "result": "token ghp_" + "C" * 30}],
                           ledger=[])
    public = dirty.claim_registry(role="public")
    assert "notes" not in public[0] and "C" * 30 not in json.dumps(public)
    assert dirty.claim_registry(role="researcher")[0]["notes"] == "private note"


def test_reporting_from_real_data():
    md = report_markdown(root=ROOT)
    assert "Negative results" in md and "HOLO-CAPACITY" in md
    data = json.loads(report_json(root=ROOT))
    assert data["claims_total"] == len(load_claims(ROOT))
    assert data["chain_valid"] is True and data["negative_results"]


# ------------------------------------------------------------------------ API
def test_api_groups_auth_validation_ratelimit():
    from fastapi.testclient import TestClient
    from nirl.api import GROUPS, create_app

    client = TestClient(create_app(root=ROOT, api_token="test-token"))
    assert client.get("/healthz").json()["groups"] == GROUPS
    assert client.get("/api/v1/claims").status_code == 401  # auth enforced
    headers = {"Authorization": "Bearer test-token"}
    for group in GROUPS:
        resp = client.get(f"/api/v1/{group}", headers=headers)
        assert resp.status_code == 200, (group, resp.text)
    claims = client.get("/api/v1/claims", headers=headers).json()
    assert claims["total"] == len(load_claims(ROOT))
    assert client.get("/api/v1/claims/NOPE", headers=headers).status_code == 404
    assert client.get("/api/v1/evidence/verify", headers=headers).json()["valid"]
    assert "/api/v1/targets" in client.get("/openapi.json").json()["paths"]

    # self-certification E4 blocked through the API too
    payload = {"claim_id": "X", "layer": "independent_reproduction",
               "reviewer_id": "author-1", "author_ids": ["author-1"],
               "verdict": "CONFIRMED", "evidence_level_requested": "E4",
               "declaration": {"identity": "author-1", "expertise": "x",
                               "affiliations": [], "financial_interests": [],
                               "conflicts": [], "scope": "x", "methodology": "x"}}
    assert client.post("/api/v1/reviews", json=payload,
                       headers=headers).status_code == 403
    bad = dict(payload, verdict="MAYBE")
    assert client.post("/api/v1/reviews", json=bad,
                       headers=headers).status_code == 422  # validation

    # writes fail closed when no token configured
    open_client = TestClient(create_app(root=ROOT, api_token=""))
    assert open_client.post("/api/v1/reviews", json=payload).status_code == 403

    # rate limit
    limited = TestClient(create_app(root=ROOT, api_token="t", rate_limit=2))
    h = {"Authorization": "Bearer t"}
    assert limited.get("/api/v1/claims", headers=h).status_code == 200
    assert limited.get("/api/v1/claims", headers=h).status_code == 200
    assert limited.get("/api/v1/claims", headers=h).status_code == 429


def test_dashboard_mobile_integrations_interfaces():
    from nirl.dashboard import DashboardExtension
    from nirl.integrations import IntegrationRegistry
    from nirl.mobile import client_manifest

    dash = DashboardExtension(root=ROOT)
    assert len(dash.views()) == len(SECTIONS)
    assert "Claims" in [c["label"] for c in dash.summary_cards()]
    assert "portal" in dash.render_view("portal-claims").lower()
    manifest = client_manifest()
    assert manifest["package"] == "org.nirl.client"
    assert manifest["physical_device_tested"] is False  # honest
    statuses = {i["name"]: i["status"] for i in IntegrationRegistry().status()}
    assert statuses["cloud"] == "not-deployed"
    assert os.environ.get("NIRL_LEDGER_APPEND") is None  # we never append
