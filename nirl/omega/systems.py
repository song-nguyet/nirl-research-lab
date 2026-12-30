"""NIRL Omega1/6/7/8: universal registry, compute abstraction, governance,
public portal. Honest capability reporting: absent hardware = NOT_RUN."""
from __future__ import annotations

import hashlib
import html
import json
import os
import platform
import shutil
import time

from .institutes import INSTITUTES

TARGET_TYPES = {"repository", "source_code", "software_package", "api", "ai_model",
                "model_weights", "dataset", "mathematical_claim",
                "scientific_hypothesis", "research_paper", "hardware_device",
                "cryptographic_protocol", "benchmark", "experimental_result",
                "product_system", "phenomenon", "theory", "simulation"}


class UniversalResearchRegistry:
    """Omega1: multi-domain target registry (extends v3.1 target registry)."""

    def __init__(self):
        self.targets: dict[str, dict] = {}

    def register(self, name, target_type, institute_id, source_url=None,
                 owner=None, version=None, license_=None, provenance=""):
        if target_type not in TARGET_TYPES:
            raise ValueError(f"bad target_type {target_type}")
        if institute_id not in {i["id"] for i in INSTITUTES}:
            raise ValueError(f"unknown institute {institute_id}")
        if not provenance:
            raise ValueError("provenance required")
        tid = "tgt-" + hashlib.sha256(
            f"{name}|{target_type}|{institute_id}".encode()).hexdigest()[:12]
        if tid in self.targets:
            raise ValueError("duplicate target id")
        t = {"target_id": tid, "name": name, "target_type": target_type,
             "institute": institute_id, "source_url": source_url, "owner": owner,
             "version": version, "license": license_, "provenance": provenance,
             "registered": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "audit_status": "REGISTERED", "related_claims": [],
             "evidence_refs": []}
        self.targets[tid] = t
        return t

    def summary(self):
        return {"targets": len(self.targets),
                "by_institute": {i: sum(1 for t in self.targets.values()
                                        if t["institute"] == i)
                                 for i in sorted({t["institute"] for t in self.targets.values()})}}


def compute_adapters() -> dict:
    """Omega6: capability adapters with real detection. Absent = NOT_RUN."""
    cpu = {"status": "PASS", "platform": platform.platform(),
           "machine": platform.machine(), "cpu_count": os.cpu_count(),
           "python": platform.python_version()}
    def probe(cmd, label):
        path = shutil.which(cmd)
        return {"status": "PASS" if path else "NOT_RUN",
                "detail": path or f"{label} not present on this VM; no capability claimed"}
    return {
        "cpu-local": cpu,
        "gpu-nvidia": probe("nvidia-smi", "NVIDIA GPU"),
        "gpu-amd": probe("rocm-smi", "AMD GPU/ROCm"),
        "npu": {"status": "NOT_RUN", "detail": "no NPU runtime detected on this VM"},
        "fpga": {"status": "NOT_RUN", "detail": "no FPGA toolchain/device on this VM"},
        "photonic": {"status": "NOT_RUN", "detail": "no photonic research hardware"},
        "mobile-android": {"status": "NOT_RUN",
                           "detail": "no physical Android device attached to this VM"},
        "cloud": {"status": "NOT_RUN",
                  "detail": "no cloud credentials authorized for NIRL Omega runs"},
        "docker-sandbox": probe("docker", "Docker"),
        "lean4": probe("lean", "Lean 4"),
        "cargo-rust": probe("cargo", "Rust/cargo"),
    }


GOVERNANCE_GATES = {
    "research_ethics": "protocol + falsification + negative results preserved",
    "human_subjects": "blocked without ethics approval record (NOT_RUN by default)",
    "data_privacy": "no private data to external services; federation = public APIs only",
    "licensing": "license recorded per target/dataset before use",
    "biosafety": "wet-lab/biotech execution closed; sequence data analysis only",
    "dual_use": "dual-use risk assessment required before security/bio publication",
    "conflict_of_interest": "reviewer COI declaration; author cannot certify own work E4",
    "publication_review": "independent review layer before public verdict",
    "cybersecurity": "untrusted code fail-closed sandbox; credentials never mounted",
}


def governance_check(protocol: dict) -> dict:
    """Omega7 gate: returns blockers; empty list = may proceed."""
    blockers = []
    if protocol.get("human_subjects") and not protocol.get("ethics_approval"):
        blockers.append("human-subject work without ethics approval")
    if protocol.get("wet_lab"):
        blockers.append("wet-lab execution outside NIRL scope (biosafety gate)")
    if protocol.get("private_data_external"):
        blockers.append("private data must not go to external services")
    if not protocol.get("falsification_condition"):
        blockers.append("missing falsification condition")
    if not protocol.get("license"):
        blockers.append("missing license metadata")
    if protocol.get("dual_use") and not protocol.get("dual_use_assessment"):
        blockers.append("dual-use work without risk assessment")
    return {"allowed": not blockers, "blockers": blockers, "gates": GOVERNANCE_GATES}


EVIDENCE_METADATA_FIELDS = ["domain", "target_scale", "observation_type",
                            "dataset_origin", "model_assumptions", "uncertainty",
                            "reproducibility", "independent_review",
                            "falsification_condition", "limitations"]


def validate_evidence_metadata(meta: dict) -> dict:
    missing = [f for f in EVIDENCE_METADATA_FIELDS if not meta.get(f)]
    if meta.get("observation_type") not in (None, "observation", "theory",
                                            "simulation", "prediction", "speculation"):
        missing.append("observation_type must separate observation/theory/simulation/prediction/speculation")
    return {"valid": not missing, "missing": missing}


def render_portal(institutes, ledger_records, federation_results,
                  lab_results, compute) -> str:
    """Omega8: public research portal / cosmic knowledge observatory (static
    HTML rendered from real current data; no credentials, no private logs)."""
    def esc(x): return html.escape(str(x))
    inst_rows = "".join(
        f"<tr><td>{esc(i['name'])}</td><td>{esc(i['target_scale'])}</td>"
        f"<td>{esc(i['execution_capability'])}</td></tr>" for i in institutes)
    fed_rows = "".join(
        f"<tr><td>{esc(f['connector'])}</td><td>{esc(f['status'])}</td>"
        f"<td>{esc(f.get('sample') or f.get('reason', ''))}</td></tr>"
        for f in federation_results)
    lab_rows = "".join(
        f"<tr><td>{esc(l['lab'])}</td><td>{esc(l['experiment'])}</td>"
        f"<td>{esc(l['status'])}</td><td>simulation (E1)</td></tr>" for l in lab_results)
    comp_rows = "".join(
        f"<tr><td>{esc(k)}</td><td>{esc(v['status'])}</td></tr>"
        for k, v in compute.items())
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>NIRL Omega - Cosmic Knowledge Observatory</title></head><body>
<h1>NIRL &Omega; Cosmic Knowledge Observatory</h1>
<p>Evidence-driven research infrastructure. Simulations are labelled
simulation, never observation. Negative results preserved.
Ledger records: {len(ledger_records)} (Ed25519-signed, hash-chained).</p>
<h2>Research institutes ({len(institutes)})</h2>
<table border="1"><tr><th>Institute</th><th>Scale</th><th>Execution capability</th></tr>{inst_rows}</table>
<h2>Data federation (real public API queries)</h2>
<table border="1"><tr><th>Connector</th><th>Status</th><th>Sample / reason</th></tr>{fed_rows}</table>
<h2>Simulation labs (E1)</h2>
<table border="1"><tr><th>Lab</th><th>Experiment</th><th>Status</th><th>Type</th></tr>{lab_rows}</table>
<h2>Compute adapters</h2>
<table border="1"><tr><th>Adapter</th><th>Status</th></tr>{comp_rows}</table>
</body></html>"""
