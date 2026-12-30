"""NIRL V2 core tests: mathematical engine, audit V2 structure, evidence
schemas/checkpoint/export-import, claim registry V2, report formats."""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ROOT = Path(__file__).resolve().parent.parent

from audit.scientific_audit.claims import V2_FIELDS, Claim, ClaimRegistry
from core.evidence_engine.ledger import Ledger
from core.evidence_engine.schema import (export_ledger, import_ledger,
                                         make_checkpoint, validate_claim,
                                         validate_evidence_record,
                                         verify_checkpoint)
from core.mathematical_engine import (boundary_sweep, check_identity,
                                      fit_complexity, numerical_stability,
                                      propagate_error_linear,
                                      propagate_error_mc, verify_formula)
from core.report_generator import (report_html, report_json,
                                   report_pdf_bytes, write_reports)


def test_math_verify_formula_and_identity():
    r = verify_formula(lambda x: np.sin(x) ** 2 + np.cos(x) ** 2,
                       lambda x: 1.0, [0.0, 0.3, 1.0, 3.0], tol=1e-12)
    assert r["pass"] and r["max_abs_error"] < 1e-12
    bad = check_identity(lambda x: x + 1, lambda x: x, [1.0, 2.0])
    assert not bad["pass"]


def test_math_boundary_stability_error_propagation():
    b = boundary_sweep(lambda x: 1.0 / x if x != 0 else float("inf"),
                       [1.0, 0.0, -1.0])
    assert b["n_finite"] == 2 and not b["all_finite"]
    s = numerical_stability(lambda v: np.array([v[0] ** 2]), [2.0])
    assert abs(s["jacobian_spectral_norm"] - 4.0) < 1e-4
    lin = propagate_error_linear(lambda v: np.array([2 * v[0]]), [1.0], [0.1])
    mc = propagate_error_mc(lambda v: np.array([2 * v[0]]), [1.0], [0.1],
                            n=2000, seed=0)
    assert abs(lin["max_output_std"] - 0.2) < 1e-6
    assert abs(mc["max_output_std"] - 0.2) < 0.02


def test_math_complexity_fit():
    sizes = [10, 20, 40, 80]
    r = fit_complexity(sizes, [0.001 * s ** 2 for s in sizes])
    assert abs(r["exponent"] - 2.0) < 1e-9 and r["r_squared"] > 0.999


def test_audit_v2_wrappers_and_dependencies():
    from audit.architecture import architecture_audit
    from audit.dependencies import audit_dependencies
    from audit.mathematics import verify_formula as vf
    from audit.scientific_claims import ClaimRegistry as CR2
    from audit.security import audit_source
    from audit.source_code import code_audit
    assert architecture_audit(ROOT)["python_files"] > 10
    assert "secret_findings" in code_audit(ROOT)
    assert vf(lambda x: x, lambda x: x, [1.0])["pass"]
    assert CR2 is ClaimRegistry
    assert "pattern_findings" in audit_source(ROOT / "core")
    dep = audit_dependencies(ROOT)
    assert dep["n_dependencies"] >= 10
    assert any(d["name"] == "numpy" and d["pinned"] for d in dep["dependencies"])
    # legacy imports still work
    from audit.mathematical_audit.checker import gram_preservation
    from audit.security_audit.checker import audit_source as legacy_audit
    assert gram_preservation()["pass"] and legacy_audit(ROOT / "core")


def _signed_ledger(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", signing_seed=os.urandom(32))
    led.append({"claim_id": "C1", "repository": "r", "evidence_level": "E1",
                "status": "PASS", "raw_result": {"x": 1}, "command": "t",
                "random_seed": 0})
    return led


def test_evidence_schema_checkpoint_export_import(tmp_path):
    led = _signed_ledger(tmp_path)
    rec = led.records()[0]
    assert validate_evidence_record(rec) == []
    assert validate_evidence_record({"claim_id": "x"}) != []
    cp = make_checkpoint(led)
    assert verify_checkpoint(cp, led)["valid"]
    led.append({"claim_id": "C2", "repository": "r", "evidence_level": "E0",
                "status": "NOT_RUN", "raw_result": None, "command": "t",
                "random_seed": 0})
    # checkpoint is a prefix: still valid after appends
    assert verify_checkpoint(cp, led)["valid"]
    tampered = dict(cp, head_hash="0" * 64)
    assert not verify_checkpoint(tampered, led)["valid"]
    out = export_ledger(led, tmp_path / "export.json")
    assert out["records"] == 2
    imported = import_ledger(tmp_path / "export.json", tmp_path / "new.jsonl")
    assert imported.verify()["valid"] and len(imported) == 2
    with pytest.raises(ValueError):
        import_ledger(tmp_path / "export.json", tmp_path / "new.jsonl")


def test_claim_registry_v2_and_legacy(tmp_path):
    legacy = Claim(claim_id="X-1", description="d", repository="holoneuralese",
                   verdict="CONFIRMED", baselines=["b1"], results="r")
    assert legacy.status == "CONFIRMED" and legacy.verdict == "CONFIRMED"
    assert legacy.claim_description == "d" and legacy.baseline == "b1"
    reg = ClaimRegistry(tmp_path / "claims.json")
    reg.add(legacy)
    reg.save()
    saved = json.loads((tmp_path / "claims.json").read_text())[0]
    for f in V2_FIELDS:
        assert f in saved
    assert validate_claim(saved) == []
    assert ClaimRegistry(tmp_path / "claims.json").by_repo("holoneuralese")


def test_real_claims_and_ledger_valid():
    reg = ClaimRegistry(ROOT / "evidence/claims.json")
    assert len(reg.claims) >= 22
    assert all(not errs for errs in reg.validate_all().values())
    led = Ledger(ROOT / "evidence/ledger/ledger.jsonl")
    result = led.verify()
    assert result["valid"] and result["records"] >= 16
    assert all(validate_evidence_record(r) == [] for r in led.records())


def test_report_formats(tmp_path):
    claims = [{"claim_id": "X", "status": "CONFIRMED",
               "claim_description": "desc <b>"}]
    html = report_html("repo-x", claims=claims)
    assert html.startswith("<!DOCTYPE html>") and "&lt;b&gt;" in html
    doc = json.loads(report_json("repo-x", claims=claims))
    assert len(doc["sections"]) == 12 and doc["claims"][0]["claim_id"] == "X"
    pdf = report_pdf_bytes("repo-x", claims=claims)
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    paths = write_reports("repo-x", tmp_path, claims=claims)
    assert all(Path(p).exists() and Path(p).stat().st_size > 0
               for p in paths.values())
