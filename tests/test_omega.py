"""NIRL Omega tests: institutes, federation contract, knowledge graph,
hypothesis certification gates, simulation labs, compute honesty, governance."""
import pytest

from nirl.omega import federation, labs
from nirl.omega.institutes import INSTITUTES, validate_institutes
from nirl.omega.knowledge_graph import HypothesisEngine, KnowledgeGraph
from nirl.omega.run_omega import seed_graph, seed_registry
from nirl.omega.systems import (compute_adapters, governance_check,
                                validate_evidence_metadata)


def test_institutes_complete_and_honest():
    v = validate_institutes()
    assert v["valid"], v
    assert v["count"] == 31  # spec says 30, enumerates 31 names; none dropped
    assert v["by_capability"]["not_run"] >= 3  # no fake wet-lab/fab/human-subject


def test_federation_contract_no_fabrication():
    assert federation.validate_connectors()["valid"]
    for name in ("esa", "materials-project"):
        r = federation.fetch_sample(name)
        assert r["status"] == "NOT_RUN" and "payload_sha256" not in r


def test_knowledge_graph_provenance_and_causation_guard():
    g = seed_graph()
    assert len(g.competing_theories("dark-energy")) == 2
    assert g.contradictions()
    with pytest.raises(ValueError):
        g.add_edge("lambda-cdm", "dark-energy", "causes", "correlation only")
    with pytest.raises(ValueError):
        g.add_node("x", "theory", "X", "theory", "")  # provenance required
    with pytest.raises(ValueError):
        g.add_node("y", "theory", "Y", "fact", "src")  # epistemic label required


def test_hypothesis_ai_cannot_certify():
    e = HypothesisEngine()
    e.propose("h1", "claim", "falsified if X", proposer="ai-1", proposer_is_ai=True)
    with pytest.raises(ValueError):
        e.certify("h1", reviewer="ai-1", reviewer_affiliated=False)
    with pytest.raises(ValueError):
        e.certify("h1", reviewer="ext", reviewer_affiliated=True)
    with pytest.raises(ValueError):
        e.certify("h1", reviewer="ext", reviewer_affiliated=False)  # no E2+ evidence
    e.advance("h1", {"evidence_level": "E2", "status": "PASS"})
    assert e.certify("h1", reviewer="ext", reviewer_affiliated=False)["certified"]
    with pytest.raises(ValueError):
        e.propose("h2", "claim", "", proposer="ai-1")  # falsification required


def test_simulation_labs_all_labelled_and_pass():
    for fn in labs.LAB_EXPERIMENTS:
        r = fn()
        assert r["observation_type"] == "simulation"
        assert r["evidence_level"] == "E1"
        assert r["status"] == "PASS", (r["experiment"], r["result"])
        assert r["falsification_condition"] and r["baseline"] and r["limitations"]


def test_unknown_phenomena_requires_falsification():
    reg = labs.UnknownPhenomenaRegistry()
    with pytest.raises(ValueError):
        reg.register("anomaly", "desc", "")
    assert reg.register("anomaly", "desc", "falsified if replicated null")["status"] == "UNRESOLVED"


def test_registry_seed_and_validation():
    reg = seed_registry()
    assert reg.summary()["targets"] == 22
    with pytest.raises(ValueError):
        reg.register("x", "repository", "no-such-institute", provenance="p")
    with pytest.raises(ValueError):
        reg.register("x", "repository", "mathematics", provenance="")


def test_compute_adapters_honest():
    c = compute_adapters()
    assert c["cpu-local"]["status"] == "PASS"
    for k in ("npu", "fpga", "photonic", "cloud", "mobile-android"):
        assert c[k]["status"] == "NOT_RUN"


def test_governance_gates_block():
    assert governance_check({"falsification_condition": "x", "license": "MIT"})["allowed"]
    assert not governance_check({"human_subjects": True,
                                 "falsification_condition": "x", "license": "MIT"})["allowed"]
    assert not governance_check({"wet_lab": True,
                                 "falsification_condition": "x", "license": "MIT"})["allowed"]
    assert not governance_check({})["allowed"]


def test_evidence_metadata_schema():
    meta = {f: "x" for f in
            ["domain", "target_scale", "dataset_origin", "model_assumptions",
             "uncertainty", "reproducibility", "independent_review",
             "falsification_condition", "limitations"]}
    meta["observation_type"] = "simulation"
    assert validate_evidence_metadata(meta)["valid"]
    meta["observation_type"] = "fact"
    assert not validate_evidence_metadata(meta)["valid"]
