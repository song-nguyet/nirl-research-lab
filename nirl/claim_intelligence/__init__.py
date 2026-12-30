"""Claim intelligence (NIRL v3.1, spec section 4).

A claim record carries the exact claim text, its hypothesis/assumptions,
the measurable outcome it predicts, falsification conditions, verification
methodology, benchmark/evidence/reviewer records and a status:

    UNVERIFIED REGISTERED TESTING PASS FAIL INCONCLUSIVE NOT_RUN
    NOT_TESTABLE_YET INVALID_RUN RETRACTED

Hard rule: a *new* transition to PASS requires acceptance criteria that
were registered before the run (``acceptance_criteria`` non-empty with
``acceptance_criteria_preregistered: true``), at least one evidence record,
and every criterion recorded as met. ``set_status`` enforces this; there is
no code path that PASSes a claim on narrative alone.

``claims-v31.json`` beside this module is the migration of the 22 v2/v3
claims in ``evidence/claims.json``: original verdicts are preserved in
``legacy_verdict``, fields the source never recorded are explicit ``null``
(listed in ``missing_fields``), and migrated PASS/FAIL statuses are
grandfathered legacy verdicts — their acceptance criteria were not
pre-registered in the source, which the records state openly.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "3.1"
DEFAULT_PATH = Path(__file__).with_name("claims-v31.json")

STATUSES = ("UNVERIFIED", "REGISTERED", "TESTING", "PASS", "FAIL",
            "INCONCLUSIVE", "NOT_RUN", "NOT_TESTABLE_YET", "INVALID_RUN",
            "RETRACTED")
REQUIRED_FIELDS = (
    "claim_id", "exact_text", "category", "domain", "original_source",
    "related_implementation", "hypothesis", "assumptions",
    "expected_measurable_outcome", "falsification_conditions",
    "verification_methodology", "benchmark_refs", "evidence_records",
    "reviewer_records", "status",
)
# Allowed forward transitions. RETRACTED is terminal; PASS/FAIL can be
# reopened to TESTING only by a new run (recorded as a new evidence record).
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "UNVERIFIED": ("REGISTERED", "NOT_TESTABLE_YET", "RETRACTED"),
    "REGISTERED": ("TESTING", "NOT_RUN", "NOT_TESTABLE_YET", "RETRACTED"),
    "TESTING": ("PASS", "FAIL", "INCONCLUSIVE", "INVALID_RUN", "RETRACTED"),
    "PASS": ("TESTING", "RETRACTED"),
    "FAIL": ("TESTING", "RETRACTED"),
    "INCONCLUSIVE": ("TESTING", "RETRACTED"),
    "NOT_RUN": ("TESTING", "NOT_TESTABLE_YET", "RETRACTED"),
    "NOT_TESTABLE_YET": ("REGISTERED", "RETRACTED"),
    "INVALID_RUN": ("TESTING", "RETRACTED"),
    "RETRACTED": (),
}


class ClaimError(ValueError):
    """Raised on invalid claim records or illegal status transitions."""


def validate_claim(claim: Any) -> list[str]:
    if not isinstance(claim, dict):
        return ["claim is not an object"]
    problems = [f"missing field: {f}" for f in REQUIRED_FIELDS if f not in claim]
    if problems:
        return problems
    if claim["status"] not in STATUSES:
        problems.append(f"invalid status: {claim['status']!r}")
    if not isinstance(claim["claim_id"], str) or not claim["claim_id"].strip():
        problems.append("claim_id must be a non-empty string")
    if not isinstance(claim["exact_text"], str) or not claim["exact_text"].strip():
        problems.append("exact_text must be a non-empty string")
    for f in ("benchmark_refs", "evidence_records", "reviewer_records"):
        if not isinstance(claim[f], list):
            problems.append(f"{f} must be a list")
    if claim["status"] == "PASS" and not claim.get("legacy_verdict"):
        problems += _pass_gate_problems(claim)
    return problems


def _pass_gate_problems(claim: dict[str, Any]) -> list[str]:
    problems = []
    criteria = claim.get("acceptance_criteria")
    if not criteria:
        problems.append("PASS requires pre-registered acceptance_criteria")
    elif not claim.get("acceptance_criteria_preregistered"):
        problems.append("PASS requires acceptance_criteria_preregistered=true")
    elif not all(isinstance(c, dict) and c.get("met") is True for c in criteria):
        problems.append("PASS requires every acceptance criterion recorded met=true")
    if not claim.get("evidence_records"):
        problems.append("PASS requires at least one evidence record")
    return problems


def set_status(claim: dict[str, Any], new_status: str) -> dict[str, Any]:
    """Transition ``claim`` to ``new_status`` in place, enforcing the rules."""
    if new_status not in STATUSES:
        raise ClaimError(f"invalid status: {new_status!r}")
    current = claim.get("status")
    if new_status not in TRANSITIONS.get(current, ()):
        raise ClaimError(f"illegal transition {current} -> {new_status}")
    if new_status == "PASS":
        problems = _pass_gate_problems(claim)
        if problems:
            raise ClaimError("; ".join(problems))
    claim["status"] = new_status
    return claim


# --- migration from evidence/claims.json (v2/v3 shape) --------------------
_LEGACY_STATUS = {"CONFIRMED": "PASS", "REJECTED": "FAIL",
                  "INCONCLUSIVE": "INCONCLUSIVE", "NOT_RUN": "NOT_RUN"}
_REPO_DOMAIN = {
    "holoneuralese": "neuralese-cognitive", "neuralese-sdk": "cryptography-privacy",
    "universal-cognitive-bus": "neuralese-cognitive", "jepa-neuralese": "ai-ml",
    "jko-neuralese": "neuralese-cognitive", "neuralese-stego-sspj": "cryptography-privacy",
    "sheaf-neuralese": "mathematics-formal", "category-topos-neuralese": "mathematics-formal",
    "koopman-neuralese": "mathematics-formal", "quantum-fisher-neuralese": "physics-quantum",
    "axiom-latentshark": "cybersecurity-adversarial",
    "yang-mills-rg-neuralese": "physics-quantum", "ads-cft-neuralese": "physics-quantum",
    "neuralese-pocket-lab": "hci-edge-ai",
}


def migrate_claim(old: dict[str, Any]) -> dict[str, Any]:
    """Migrate one legacy claim; unrecorded fields stay null, never invented."""
    repo = old.get("repository")
    claim: dict[str, Any] = {
        "claim_id": old.get("claim_id"),
        "exact_text": old.get("claim_description") or old.get("claim_title"),
        "category": old.get("claim_category"),
        "domain": _REPO_DOMAIN.get(repo),
        "original_source": {"repository": repo, "commit_sha": old.get("commit_sha"),
                            "reference": old.get("original_evidence")},
        "related_implementation": repo,
        "target_id": f"repo-{repo}" if repo else None,
        "hypothesis": None,
        "assumptions": None,
        "expected_measurable_outcome": None,
        "falsification_conditions": None,
        "verification_methodology": old.get("verification_method"),
        "benchmark_refs": [old["benchmark_id"]] if old.get("benchmark_id") else [],
        "evidence_records": [{
            "reference": old.get("original_evidence"),
            "evidence_level": old.get("evidence_level"),
            "dataset": old.get("dataset"), "baseline": old.get("baseline"),
            "result": old.get("result"), "limitations": old.get("limitations"),
            "confidence": old.get("confidence")}],
        "reviewer_records": ([{"reviewer": old["reviewer"],
                               "verdict": old.get("verdict") or old.get("status")}]
                             if old.get("reviewer") else []),
        "status": _LEGACY_STATUS.get(old.get("status"), "UNVERIFIED"),
        "legacy_verdict": old.get("verdict") or old.get("status"),
        "acceptance_criteria": None,
        "acceptance_criteria_preregistered": False,
        "migration_note": ("Migrated from evidence/claims.json; legacy verdict "
                           "preserved. Acceptance criteria/hypothesis/"
                           "falsification were not recorded in the source and "
                           "remain null — a future PASS requires pre-registered "
                           "criteria and a new run."),
    }
    claim["missing_fields"] = [f for f in ("hypothesis", "assumptions",
        "expected_measurable_outcome", "falsification_conditions",
        "acceptance_criteria") if claim[f] is None]
    return claim


def load_claims(path: str | Path = DEFAULT_PATH) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    claims = data["claims"] if isinstance(data, dict) else data
    for c in claims:
        problems = validate_claim(c)
        if problems:
            raise ClaimError(f"{c.get('claim_id')}: " + "; ".join(problems))
    return claims


__all__ = ["STATUSES", "REQUIRED_FIELDS", "TRANSITIONS", "SCHEMA_VERSION",
           "DEFAULT_PATH", "ClaimError", "validate_claim", "set_status",
           "migrate_claim", "load_claims"]
