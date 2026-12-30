"""NIRL v3: claim intelligence, preregistration, graph, math, review, views."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from core.claim_intelligence import (
    SPEC_FIELDS, ClaimV3, Preregistration, PreregistrationError,
    PreregistrationRegistry, ReviewError, ReviewRegistry, Reviewer,
    build_claim_graph, build_from_repo, cap_evidence_level,
    enforce_experiment, migrate_v2_claim, migrate_v2_claims)
from core.mathematical_engine.lean_backend import check_lean_proof, lean_capabilities
from core.mathematical_engine.symbolic import (
    capabilities, classify_result, counterexample_search, differentiate,
    high_precision_eval, integrate, verify_identity_symbolic)
from dashboard import data
from dashboard.app import ALL_VIEWS, VIEWS, VIEWS_V3, app

ROOT = Path(__file__).resolve().parent.parent
V2_CLAIMS = json.loads((ROOT / "evidence" / "claims.json").read_text())
client = TestClient(app)


def make_prereg(**overrides):
    fields = dict(
        claim_id="TEST-CLAIM", hypothesis="metric >= 0.9",
        primary_endpoint="top1", baselines=["gaussian"],
        dataset_splits={"train": "seeded-synthetic", "test": "held-out"},
        seed_schedule=[0, 1, 2], stopping_rules="fixed 3 seeds, no peeking",
        statistical_plan={"test": "bootstrap CI", "alpha": 0.05},
        compute_budget={"cpu_hours": 1},
        falsification_condition="top1 < 0.9 on held-out split",
        registered_at="2026-12-01T00:00:00Z")
    fields.update(overrides)
    return Preregistration(**fields)


# ------------------------------------------------------------------- schema
def test_claim_v3_has_all_spec_fields():
    claim = ClaimV3(claim_id="X-1", repository="repo")
    for name in SPEC_FIELDS:
        assert hasattr(claim, name), name
    assert len(SPEC_FIELDS) == 27


def test_migrate_all_22_real_claims():
    migrated = migrate_v2_claims(V2_CLAIMS)
    assert len(migrated) == 22
    for claim in migrated:
        assert claim.validate() == [], (claim.claim_id, claim.validate())
        assert claim.repository_commit and len(claim.repository_commit) == 40
        # V2 never recorded these: None + listed missing, never invented
        for name in ("author", "source_file", "source_line", "primary_metric",
                     "falsification_condition", "dataset_hash", "model_hash",
                     "negative_control", "statistical_plan"):
            assert getattr(claim, name) is None, (claim.claim_id, name)
            assert name in claim.missing_fields
        assert claim.reviewer == "nirl-lab"  # reviewer is not the author
    verdicts = [c.verdict for c in migrated]
    assert verdicts.count("CONFIRMED") == 10
    assert verdicts.count("REJECTED") == 8
    assert verdicts.count("INCONCLUSIVE") == 3
    assert verdicts.count("NOT_RUN") == 1
    statuses = [c.status for c in migrated]
    assert statuses.count("PASS") == 10 and statuses.count("FAIL") == 8


def test_unoperationalizable_claim_is_not_testable_yet():
    bare = migrate_v2_claim({"claim_id": "VAGUE-1", "repository": "repo",
                             "claim_title": "It works great",
                             "status": "CONFIRMED"})
    assert bare.status == "NOT_TESTABLE_YET"
    assert bare.verdict == "NOT_TESTABLE_YET"  # legacy PASS not promoted
    assert bare.legacy["status"] == "CONFIRMED"


def test_schema_validation_catches_bad_records():
    bad = ClaimV3(claim_id="bad id!", repository="", repository_commit="xyz",
                  source_line=0, evidence_level="E9", status="PASS",
                  verdict="REJECTED", dataset_hash="not-a-hash")
    errors = bad.validate()
    assert len(errors) >= 6
    with pytest.raises(ValueError):
        bad.validate(raise_on_error=True)
    ok = ClaimV3.from_dict(migrate_v2_claim(V2_CLAIMS[0]).to_dict())
    assert ok.claim_id == V2_CLAIMS[0]["claim_id"] and ok.validate() == []


# ----------------------------------------------------------- preregistration
def test_preregistration_hash_and_amendment_log():
    prereg = make_prereg()
    assert prereg.validate() == [] and prereg.verify_hash()
    prereg.primary_endpoint = "changed-silently"
    assert not prereg.verify_hash()  # silent edit is detectable
    prereg = make_prereg()
    with pytest.raises(PreregistrationError):
        prereg.amend({"primary_endpoint": "x"}, reason="", has_results=True)
    prereg.amend({"primary_endpoint": "top1-v2"}, reason="typo fix",
                 has_results=True, amended_by="reviewer-a")
    assert prereg.version == 2 and prereg.verify_hash()
    assert prereg.change_log[0]["after_results"] is True
    assert prereg.original_hash != prereg.content_hash
    with pytest.raises(PreregistrationError):
        prereg.amend({"registered_at": "2020-01-01T00:00:00Z"}, reason="backdate")


def test_enforcement_blocks_e2_e3_without_valid_preregistration():
    start = "2026-12-30T00:00:00Z"
    with pytest.raises(PreregistrationError):
        enforce_experiment("E2", "TEST-CLAIM", None, start)
    blocked = enforce_experiment("E3", "TEST-CLAIM", None, start,
                                 mode="invalid_run")
    assert blocked["allowed"] is False and blocked["status"] == "INVALID_RUN"
    # post-hoc registration does not count
    late = make_prereg(registered_at="2026-12-31T00:00:00Z")
    assert enforce_experiment("E2", "TEST-CLAIM", late, start,
                              mode="invalid_run")["status"] == "INVALID_RUN"
    # wrong claim / incomplete protocol also blocked
    assert enforce_experiment("E2", "OTHER", make_prereg(), start,
                              mode="invalid_run")["allowed"] is False
    incomplete = make_prereg(falsification_condition="")
    assert enforce_experiment("E2", "TEST-CLAIM", incomplete, start,
                              mode="invalid_run")["allowed"] is False
    # valid, predating preregistration passes; E1 needs none
    ok = enforce_experiment("E2", "TEST-CLAIM", make_prereg(), start)
    assert ok["allowed"] is True and ok["preregistration_hash"]
    assert enforce_experiment("E1", "TEST-CLAIM", None, start)["allowed"]


def test_preregistration_registry_roundtrip(tmp_path):
    reg = PreregistrationRegistry()
    reg.register(make_prereg())
    with pytest.raises(PreregistrationError):
        reg.register(make_prereg(primary_endpoint="different"))
    reg.save(tmp_path)
    loaded = PreregistrationRegistry.load(tmp_path)
    assert loaded.get("TEST-CLAIM").verify_hash()


# --------------------------------------------------------------------- graph
def test_claim_graph_on_real_evidence():
    graph = build_from_repo(ROOT)
    counts = graph["counts"]
    assert counts["nodes_by_type"]["claim"] == 22
    assert counts["nodes_by_type"]["verdict"] == 22
    assert counts["nodes_by_type"]["experiment"] == len(data.ledger())
    findings = graph["findings"]
    # V2 recorded no source_file for any claim: all flagged, none invented
    assert len(findings["claims_without_implementation"]) == 22
    assert findings["missing_field_counts"]["author"] == 22
    # v3.1 benchmark + Omega federation/lab records carry benchmark-style
    # claim_ids, not scientific-claim registry entries: they are orphans by
    # design and must be exactly those, nothing else silently unlinked.
    orphans = findings["orphan_experiments"]
    assert orphans and all(
        o["claim_id"].startswith(("V31-", "OMEGA-")) for o in orphans)
    assert set(findings["claims_without_evidence"]) <= {
        c["claim_id"] for c in V2_CLAIMS}
    # exported file exists and matches the same claim count
    exported = json.loads((ROOT / "evidence" / "claim-graph-v3.json").read_text())
    assert exported["counts"]["nodes_by_type"]["claim"] == 22
    assert exported["schema"] == "nirl-claim-graph-v3"


def test_graph_detects_stale_commit_and_orphans():
    claim = migrate_v2_claim(V2_CLAIMS[0])
    graph, findings = build_claim_graph(
        [claim],
        ledger=[{"claim_id": "GHOST", "experiment_id": "e1",
                 "record_hash": "abc"}],
        current_commits={claim.repository: "f" * 40},
        code_refs={claim.claim_id: ["tests/test_x.py"]})
    assert findings["stale_commit_claims"][0]["claim_id"] == claim.claim_id
    assert findings["orphan_experiments"][0]["claim_id"] == "GHOST"
    assert claim.claim_id not in findings["claims_without_test"]
    assert graph.neighbours(f"claim:{claim.claim_id}", "checked_by")


# --------------------------------------------------------------- mathematics
def test_symbolic_layer_real_results():
    caps = capabilities()
    if not caps["sympy"]["available"]:
        pytest.skip("sympy not installed in this environment")
    proof = verify_identity_symbolic("(x+1)**2", "x**2+2*x+1", ["x"])
    assert proof["status"] == "PASS"
    assert proof["classification"] == "formal_proof"
    trig = verify_identity_symbolic("sin(x)**2+cos(x)**2", "1", ["x"])
    assert trig["classification"] == "formal_proof"
    refuted = verify_identity_symbolic("x+1", "x+2", ["x"])
    assert refuted["status"] == "FAIL"
    assert refuted["classification"] == "counterexample"
    unknown = verify_identity_symbolic("x**2", "x", ["x"])
    assert unknown["classification"] == "inconclusive"  # not upgraded
    assert differentiate("x**3", "x")["result"] == "3*x**2"
    assert integrate("x", "x", (0, 1))["result"] == "1/2"
    hp = high_precision_eval("sqrt(2)", dps=30)
    assert hp["classification"] == "numerical"
    assert hp["value"].startswith("1.41421356237309504880")


def test_counterexample_search_finds_and_shrinks():
    found = counterexample_search(lambda x: x * x >= x, [(-2, 2)], seed=1)
    assert found["status"] == "FAIL"
    assert found["classification"] == "counterexample"
    x = found["counterexample"][0]
    assert x * x < x and abs(x) < 0.01  # shrunk toward 0
    none = counterexample_search(lambda x: x * x >= 0, [(-2, 2)], seed=1,
                                 n_samples=200)
    assert none["status"] == "PASS" and none["classification"] == "empirical"
    assert classify_result("sampled_identity", True) == "numerical"
    assert classify_result("random_search", True) == "empirical"
    assert classify_result("lean", None) == "NOT_RUN"


def test_lean_backend_never_simulates():
    caps = lean_capabilities()
    result = check_lean_proof(source="theorem t : 1 = 1 := rfl")
    if caps["lean_available"]:
        assert result["status"] == "PASS"
        assert result["classification"] == "formal_proof"
    else:
        assert caps["status"] == "NOT_RUN" and caps["guidance"]
        assert result["status"] == "NOT_RUN"
        assert result["classification"] == "NOT_RUN"


# -------------------------------------------------------------------- review
def test_review_coi_caps_and_verdict_separation():
    reg = ReviewRegistry()
    with pytest.raises(ReviewError):
        reg.register_reviewer(Reviewer(reviewer_id="silent", coi_declaration=""))
    reg.register_reviewer(Reviewer(reviewer_id="author-a",
                                   coi_declaration="authored the repo",
                                   authored_repositories=["holoneuralese"]))
    reg.register_reviewer(Reviewer(reviewer_id="indep-b",
                                   coi_declaration="none"))
    # author-run: derived, capped at E3 even when claiming E4
    author_run = reg.submit_review("HOLO-CAPACITY", "author-a", "CONFIRMED",
                                   evidence_level="E4",
                                   repository="holoneuralese")
    assert author_run.run_type == "author"
    assert author_run.evidence_level == "E3" and author_run.conflicts
    summary = reg.verdict_summary("HOLO-CAPACITY")
    assert summary["independent_consensus"] is None
    assert summary["status"] == "NOT_RUN"  # author verdict is not consensus
    indep = reg.submit_review("HOLO-CAPACITY", "indep-b", "CONFIRMED",
                              evidence_level="E4", repository="holoneuralese")
    assert indep.run_type == "independent" and indep.evidence_level == "E4"
    summary = reg.verdict_summary("HOLO-CAPACITY")
    assert summary["independent_consensus"] == "CONFIRMED"
    assert len(summary["author_verdicts"]) == 1
    assert len(summary["independent_verdicts"]) == 1
    assert cap_evidence_level("E4", "author", False) == "E3"
    with pytest.raises(ReviewError):
        reg.submit_review("X", "unregistered", "CONFIRMED")


def test_dispute_adjudication_recusal(tmp_path):
    reg = ReviewRegistry()
    for rid in ("opener", "reviewer-a", "judge"):
        reg.register_reviewer(Reviewer(reviewer_id=rid, coi_declaration="none"))
    reg.submit_review("C-1", "reviewer-a", "CONFIRMED", repository="repo")
    reg.open_dispute("D-1", "C-1", opened_by="opener", reason="seed cherry-picked")
    assert reg.verdict_summary("C-1")["open_disputes"] == ["D-1"]
    with pytest.raises(ReviewError):  # reviewer of the claim must recuse
        reg.adjudicate("D-1", "reviewer-a", "UPHELD", "fine")
    resolved = reg.adjudicate("D-1", "judge", "OVERTURNED",
                              "independent rerun disagrees")
    assert resolved.status == "OVERTURNED" and resolved.resolved_at
    reg.save(tmp_path / "reviews.json")
    loaded = ReviewRegistry.load(tmp_path / "reviews.json")
    assert loaded.disputes["D-1"].status == "OVERTURNED"
    assert loaded.verdict_summary("C-1")["independent_consensus"] == "CONFIRMED"


# ----------------------------------------------------------------- dashboard
def test_dashboard_seventeen_views_old_ten_intact():
    assert len(VIEWS) == 10 and len(VIEWS_V3) == 7 and len(ALL_VIEWS) == 17
    for href, name in ALL_VIEWS:
        r = client.get(href)
        assert r.status_code == 200, href
        assert name in r.text, href


def test_dashboard_v3_views_show_real_data_and_not_run():
    graph = client.get("/api/claim-graph").json()
    assert graph["counts"]["nodes_by_type"]["claim"] == 22
    claims_v3 = client.get("/api/claims-v3").json()
    assert len(claims_v3) == 22
    assert all(c["author"] is None for c in claims_v3)
    math = client.get("/api/mathematical").json()
    assert math["claims"] and "capabilities" in math
    assert math["formal_proof_status"] in ("PASS", "NOT_RUN")
    assert "NOT_RUN" in client.get("/red-team").text
    assert "NOT_RUN" in client.get("/privacy").text
    repro = client.get("/api/reproduction").json()
    assert repro["ledger_records"] == len(data.ledger())
    assert repro["independent_reproduction"]["status"] == "NOT_RUN"
    assert client.get("/api/reviewers").json()["status"] == "NOT_RUN"
    prereg = client.get("/api/preregistration").json()
    assert prereg["status"] == "NOT_RUN"
    assert prereg["claims_at_enforced_levels"] == []  # registry claims still E0/E1
    exported = client.get("/api/export/claims_v3.json").json()
    assert len(exported) == 22
