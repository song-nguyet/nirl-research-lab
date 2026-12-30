"""NIRL Omega runner: federation queries + simulation labs -> signed evidence.

Appends NEW records only; existing evidence never overwritten. Signing seed
read from evidence/ledger/signing_seed.hex (local, never committed).
Run: python3 -m nirl.omega.run_omega
"""
from __future__ import annotations

import hashlib
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.evidence_engine.ledger import Ledger  # noqa: E402
from nirl.omega import federation, labs  # noqa: E402
from nirl.omega.institutes import INSTITUTES, validate_institutes  # noqa: E402
from nirl.omega.knowledge_graph import HypothesisEngine, KnowledgeGraph  # noqa: E402
from nirl.omega.systems import (UniversalResearchRegistry, compute_adapters,  # noqa: E402
                                governance_check, render_portal,
                                validate_evidence_metadata)

NEURALESE_REPOS = ["holoneuralese", "neuralese-sdk", "jko-neuralese",
                   "neuralese-stego-sspj", "neuralese-pocket-lab", "sheaf-neuralese",
                   "koopman-neuralese", "axiom-latentshark", "universal-cognitive-bus",
                   "quantum-fisher-neuralese", "yang-mills-rg-neuralese",
                   "ads-cft-neuralese", "category-topos-neuralese", "jepa-neuralese",
                   "song-nguyet.github.io", "song-nguyet"]


def seed_registry() -> UniversalResearchRegistry:
    reg = UniversalResearchRegistry()
    for repo in NEURALESE_REPOS:
        reg.register(repo, "repository", "neuralese-research",
                     source_url=f"https://github.com/song-nguyet/{repo}",
                     owner="song-nguyet", provenance="v3.1 scan manifest; read-only target")
    for name, typ, inst, prov in [
        ("NTP v0.4 protocol", "cryptographic_protocol", "neuralese-research", "neuralese-sdk audit F-01..F-07"),
        ("CHSH inequality", "mathematical_claim", "quantum-physics", "Bell/CHSH literature"),
        ("LambdaCDM expansion", "theory", "cosmology", "standard cosmology model"),
        ("UniProt insulin entry", "dataset", "molecular-biology", "federation query, CC BY 4.0"),
        ("CERN Open Data records", "dataset", "particle-physics", "federation query, per-record license"),
        ("NOAA weather points", "dataset", "climate-science", "federation query, public domain"),
    ]:
        reg.register(name, typ, inst, provenance=prov)
    return reg


def seed_graph() -> KnowledgeGraph:
    g = KnowledgeGraph()
    g.add_node("dark-energy", "concept", "Cosmic acceleration", "observation",
               "supernova/CMB literature (federation-verifiable)")
    g.add_node("lambda-cdm", "theory", "LambdaCDM", "theory", "standard model of cosmology")
    g.add_node("modified-gravity", "theory", "Modified gravity alternatives", "theory",
               "competing theory literature")
    g.add_node("friedmann-eq", "equation", "Friedmann equations", "theory", "GR derivation")
    g.add_node("age-sim", "experiment", "LCDM age integral (NIRL Omega)", "simulation",
               "nirl.omega.labs.cosmology_friedmann")
    g.add_node("h0-tension", "contradiction", "H0 tension local vs CMB", "observation",
               "published measurements disagree beyond stated errors")
    g.add_edge("lambda-cdm", "dark-energy", "explains", "Lambda term drives acceleration")
    g.add_edge("modified-gravity", "dark-energy", "explains", "competing explanation, kept coexisting")
    g.add_edge("friedmann-eq", "lambda-cdm", "formalizes", "GR + FLRW metric")
    g.add_edge("age-sim", "lambda-cdm", "tests", "parameter-dependent age consistency")
    g.add_edge("h0-tension", "lambda-cdm", "contradicts", "unresolved; preserved, not hidden")
    return g


def main(append_ledger: bool = True) -> dict:
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    inst_check = validate_institutes()
    reg = seed_registry()
    graph = seed_graph()
    engine = HypothesisEngine()
    engine.propose("omega-h1", "UCB rotation preserves Gram matrix, enabling dictionary re-identification",
                   "Gram attack Top-1 at chance under preregistered protocol",
                   proposer="nirl-omega-ai", proposer_is_ai=True)

    fed = [federation.fetch_sample(name) for name in federation.CONNECTORS]
    lab_results = [fn() for fn in labs.LAB_EXPERIMENTS]
    compute = compute_adapters()
    gov = governance_check({"falsification_condition": "stated per experiment",
                            "license": "recorded per connector/target"})

    summary = {
        "started": started, "institutes": inst_check,
        "registry": reg.summary(), "knowledge_graph": graph.summary(),
        "competing_theories_dark_energy": [t["id"] for t in graph.competing_theories("dark-energy")],
        "federation": fed, "labs": lab_results, "compute": compute,
        "governance": gov, "not_run_labs": labs.NOT_RUN_LABS,
        "hypothesis_engine": {"proposed": "omega-h1", "epistemic": "speculation",
                              "certified": False,
                              "note": "AI proposer cannot certify; E4 needs unaffiliated party"},
    }

    out = ROOT / "evidence" / "omega"
    out.mkdir(parents=True, exist_ok=True)
    (out / "omega-run.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    (out / "registry.json").write_text(json.dumps(
        {"targets": list(reg.targets.values())}, indent=1, ensure_ascii=False))
    (out / "knowledge-graph.json").write_text(json.dumps(
        {"nodes": list(graph.nodes.values()), "edges": graph.edges}, indent=1, ensure_ascii=False))

    seed_path = ROOT / "evidence" / "ledger" / "signing_seed.hex"
    seed = bytes.fromhex(seed_path.read_text().strip()) if seed_path.exists() else None
    ledger = Ledger(ROOT / "evidence" / "ledger" / "ledger.jsonl", signing_seed=seed)
    before = len(ledger)

    def meta(domain, scale, obs, origin, assumptions, uncertainty, fals):
        m = {"domain": domain, "target_scale": scale, "observation_type": obs,
             "dataset_origin": origin, "model_assumptions": assumptions,
             "uncertainty": uncertainty, "reproducibility": "manifest + seed in record",
             "independent_review": "none yet; E4 requires unaffiliated party",
             "falsification_condition": fals, "limitations": "see record limitations"}
        assert validate_evidence_metadata(m)["valid"]
        return m

    records = []
    if append_ledger:
        for f in fed:
            records.append(ledger.append({
                "experiment_id": f"omega-fed-{f['connector']}",
                "claim_id": f"OMEGA-FED-{f['connector'].upper()}",
                "repository": "nirl-research-lab", "commit_sha": None,
                "source_hash": f.get("payload_sha256"),
                "command": "python3 -m nirl.omega.run_omega",
                "random_seed": 0, "raw_result": f,
                "evidence_level": "E2" if f["status"] == "PASS" else "E0",
                "status": f["status"], "reviewer": None,
                "limitations": ["single small query; payload hashed, not redistributed",
                                f"license: {f['license']}"],
                "omega_metadata": meta("data-federation", "planetary-cosmic", "observation",
                                       f["source"], "public API as documented",
                                       "source-side availability", "query fails or license unclear"),
            }))
        for l in lab_results:
            records.append(ledger.append({
                "experiment_id": f"omega-lab-{l['experiment']}",
                "claim_id": f"OMEGA-{l['lab'].upper()}",
                "repository": "nirl-research-lab", "commit_sha": None,
                "source_hash": hashlib.sha256(
                    Path(__file__).with_name("labs.py").read_bytes()).hexdigest(),
                "command": "python3 -m nirl.omega.run_omega",
                "random_seed": 0, "raw_result": l,
                "evidence_level": "E1", "status": l["status"], "reviewer": None,
                "limitations": l["limitations"] + ["SIMULATION, not observation of physical reality"],
                "omega_metadata": meta(l["lab"], "varies", "simulation",
                                       "synthetic, generated in-run",
                                       "stated in experiment baseline",
                                       "seed 0; analytic baseline",
                                       l["falsification_condition"]),
            }))
        records.append(ledger.append({
            "experiment_id": "omega-foundation",
            "claim_id": "OMEGA-FOUNDATION",
            "repository": "nirl-research-lab", "commit_sha": None, "source_hash": None,
            "command": "python3 -m nirl.omega.run_omega", "random_seed": 0,
            "raw_result": {"institutes": inst_check, "registry": reg.summary(),
                           "knowledge_graph": graph.summary(), "compute": compute,
                           "governance": gov, "not_run_labs": labs.NOT_RUN_LABS,
                           "platform": platform.platform()},
            "evidence_level": "E1", "status": "PASS" if inst_check["valid"] else "FAIL",
            "reviewer": None,
            "limitations": ["31 named institutes vs spec '30' - discrepancy recorded",
                            "hardware/cloud/photonic adapters NOT_RUN where absent"],
            "omega_metadata": meta("universal", "microscopic-to-cosmic", "theory",
                                   "spec + v3.1 registry", "protocols as documented",
                                   "capability labels enforced by tests",
                                   "institute/registry validation fails"),
        }))

    verify = ledger.verify()
    portal = render_portal(INSTITUTES, ledger.records(), fed, lab_results, compute)
    (ROOT / "docs" / "omega-portal.html").write_text(portal)
    summary["ledger"] = {"before": before, "appended": len(records),
                         "after": len(ledger), "verify": verify}
    (out / "omega-run.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps({"institutes": inst_check, "registry": reg.summary(),
                      "federation": {f["connector"]: f["status"] for f in fed},
                      "labs": {l["experiment"]: l["status"] for l in lab_results},
                      "ledger": summary["ledger"]}, indent=1, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    main()
