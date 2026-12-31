"""NIRL v3.1: domains, universal target registry, claim intelligence,
schemas, policies. Run: pytest tests/test_v31_registry.py -q"""
import copy
import json
from collections import Counter
from pathlib import Path

import pytest

import nirl
from nirl.domains import DOMAINS, DOMAIN_IDS, get_domain, render_markdown, validate_domains
from nirl.universal_target_registry import (
    TARGET_TYPES, RegistryError, UniversalTargetRegistry, load_default_registry,
    validate_target)
from nirl.claim_intelligence import (
    STATUSES, ClaimError, load_claims, migrate_claim, set_status, validate_claim)
from nirl.schemas import SCHEMA_NAMES, load_all_schemas, load_schema
from nirl.policies import POLICY_FILES, POLICY_RULES, policy_text

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_REPOS = ["holoneuralese", "neuralese-sdk", "jko-neuralese",
                  "neuralese-stego-sspj", "neuralese-pocket-lab", "sheaf-neuralese",
                  "koopman-neuralese", "axiom-latentshark", "universal-cognitive-bus",
                  "quantum-fisher-neuralese", "yang-mills-rg-neuralese",
                  "ads-cft-neuralese", "category-topos-neuralese", "jepa-neuralese",
                  "song-nguyet.github.io", "song-nguyet"]


# --- package / legacy CLI -------------------------------------------------
def test_version_and_legacy_main_reexport():
    assert nirl.__version__ == "3.1.0"
    assert callable(nirl.main)  # v3.0 nirl.py:main, entry point preserved


# --- domains ---------------------------------------------------------------
def test_sixteen_domains_complete_and_valid():
    assert len(DOMAINS) == 16 and len(set(DOMAIN_IDS)) == 16
    assert validate_domains() == []
    for d in DOMAINS:
        assert len(d["methodology"]) >= 3
        assert len(d["benchmark_protocols"]) >= 2
        assert d["required_reviewers"] and d["acceptance_criteria"]
        json.dumps(d)  # structured data, JSON-serialisable


def test_domain_markdown_and_json_rendered():
    md = render_markdown()
    for d in DOMAINS:
        assert d["name"] in md and d["id"] in md
    on_disk = (ROOT / "nirl/domains/README.md").read_text()
    assert on_disk == md  # generated file in sync with data
    data = json.loads((ROOT / "nirl/domains/domains.json").read_text())
    assert [d["id"] for d in data["domains"]] == DOMAIN_IDS
    assert get_domain("cryptography-privacy")["name"].startswith("Cryptography")
    with pytest.raises(KeyError):
        get_domain("nope")


# --- registry --------------------------------------------------------------
def test_fifteen_target_types():
    assert len(TARGET_TYPES) == 15
    for t in ("repository", "ai_model", "model_weights", "dataset",
              "cryptographic_protocol", "hardware_device", "benchmark",
              "experimental_result", "product_technical_system"):
        assert t in TARGET_TYPES


def test_seeded_registry_real_targets():
    reg = load_default_registry()
    repos = reg.list(type="repository")
    assert sorted(t["name"] for t in repos) == sorted(EXPECTED_REPOS)
    scan = {r["repository"].split("/")[1]: r for r in
            json.loads((ROOT / "evidence/manifests/scan.json").read_text())["scanned"]}
    for t in repos:  # SHA/license copied from scan evidence, not invented
        assert t["version"] == scan[t["name"]]["commit_sha"]
        assert t["license"] == scan[t["name"]]["license"]
        assert t["owner"] == "song-nguyet" and t["domain"] in DOMAIN_IDS
        assert validate_target(t) == []
    types = Counter(t["type"] for t in reg.list())
    assert types["model_weights"] == 3 and types["cryptographic_protocol"] == 1
    assert len(reg) == 22
    for t in reg.list():  # every extra target states its evidence source
        assert t["provenance"] and t["evidence_references"]


def test_registry_unique_id_validation_and_persistence(tmp_path):
    reg = load_default_registry()
    dup = reg.list()[0]
    with pytest.raises(RegistryError):
        reg.register(dup)
    bad = copy.deepcopy(dup); bad["target_id"] = "Bad ID!"; bad["type"] = "nope"
    assert validate_target(bad)
    with pytest.raises(RegistryError):
        reg.register(bad)
    missing = copy.deepcopy(dup); del missing["license"]
    assert "missing field: license" in validate_target(missing)
    path = reg.save(tmp_path / "targets.json")
    again = UniversalTargetRegistry.load(path)
    assert len(again) == len(reg)
    assert again.get("repo-holoneuralese")["name"] == "holoneuralese"
    assert again.list(domain="physics-quantum")


# --- claims ----------------------------------------------------------------
def test_migrated_claims_preserve_legacy_verdicts():
    claims = load_claims()
    assert len(claims) == 22
    assert Counter(c["status"] for c in claims) == {
        "PASS": 10, "FAIL": 8, "INCONCLUSIVE": 3, "NOT_RUN": 1}
    old = {c["claim_id"]: c for c in
           json.loads((ROOT / "evidence/claims.json").read_text())}
    for c in claims:
        assert validate_claim(c) == []
        # legacy_verdict is the pre-correction historical value; a claim
        # corrected in claims.json records the original in verdict_correction
        orig = old[c["claim_id"]]
        historical = orig.get("verdict_correction", {}).get("from", orig["verdict"])
        assert c["legacy_verdict"] == historical
        assert c["exact_text"] == old[c["claim_id"]]["claim_description"]
        assert c["domain"] in DOMAIN_IDS
        assert c["hypothesis"] is None and "hypothesis" in c["missing_fields"]
        assert c["acceptance_criteria"] is None  # not invented in migration


def _fresh_claim():
    return {"claim_id": "T-1", "exact_text": "x >= 1", "category": "test",
            "domain": "ai-ml", "original_source": None,
            "related_implementation": None, "hypothesis": "h",
            "assumptions": [], "expected_measurable_outcome": "x",
            "falsification_conditions": ["x < 1"],
            "verification_methodology": "run it", "benchmark_refs": [],
            "evidence_records": [], "reviewer_records": [], "status": "UNVERIFIED"}


def test_claim_statuses_and_pass_gate():
    assert len(STATUSES) == 10
    c = _fresh_claim()
    with pytest.raises(ClaimError):
        set_status(c, "PASS")  # illegal jump + no criteria
    set_status(c, "REGISTERED"); set_status(c, "TESTING")
    with pytest.raises(ClaimError):
        set_status(c, "PASS")  # no pre-registered criteria / evidence
    c["acceptance_criteria"] = [{"criterion": "x>=1", "met": True}]
    c["acceptance_criteria_preregistered"] = True
    with pytest.raises(ClaimError):
        set_status(c, "PASS")  # still no evidence record
    c["evidence_records"] = [{"reference": "run-1", "evidence_level": "E1"}]
    set_status(c, "PASS")
    assert validate_claim(c) == []
    set_status(c, "RETRACTED")
    with pytest.raises(ClaimError):
        set_status(c, "TESTING")  # terminal


def test_migrate_claim_nulls_not_invented():
    c = migrate_claim({"claim_id": "X", "repository": "holoneuralese",
                       "claim_description": "d", "status": "CONFIRMED",
                       "verdict": "CONFIRMED"})
    assert c["status"] == "PASS" and c["legacy_verdict"] == "CONFIRMED"
    assert c["target_id"] == "repo-holoneuralese"
    assert set(c["missing_fields"]) >= {"hypothesis", "acceptance_criteria"}


# --- schemas & policies ------------------------------------------------------
def test_schemas_valid_and_cover_records():
    schemas = load_all_schemas()
    assert set(schemas) == set(SCHEMA_NAMES) == {
        "target", "claim", "experiment", "evidence"}
    jsonschema = pytest.importorskip("jsonschema")
    for s in schemas.values():
        jsonschema.Draft202012Validator.check_schema(s)
    reg = load_default_registry()
    for t in reg.list():
        jsonschema.validate(t, load_schema("target"))
    for c in load_claims():
        jsonschema.validate(c, load_schema("claim"))
    with pytest.raises(KeyError):
        load_schema("nope")


def test_policies_present_and_consistent():
    for f in POLICY_FILES:
        assert len(policy_text(f)) > 200
    assert POLICY_RULES["evidence"]["pass_requires_preregistered_criteria_all_met"]
    assert POLICY_RULES["security"]["sandbox_fail_closed"]
    assert "NOT_RUN" in policy_text("evidence.md")
