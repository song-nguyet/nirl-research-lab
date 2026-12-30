"""Evidence portal + public evidence portal (NIRL v3.1).

Renders project pages, claim registry, experiment history, benchmarks,
ledger, reproduction packages, reports, reviewer statements, COI
disclosures and retraction history from real data (evidence/claims.json +
ledger, read-only). RBAC: public sees only public-safe fields; private
fields (reviewer notes, raw logs, anything secret-looking) are stripped
and secret patterns redacted before rendering.
"""
from __future__ import annotations

import html
import json
from collections import Counter

from nirl.evidence_engine import load_claims, load_ledger, verify_chain
from nirl.security_lab import authorize, redact_secrets

SECTIONS = ["projects", "claims", "experiments", "benchmarks", "ledger",
            "reproductions", "reports", "reviewer_statements", "coi",
            "retractions"]

_PRIVATE_FIELDS = {"notes", "raw_log", "log", "token", "api_key", "secret",
                   "password", "signing_seed", "private_key", "env"}


def sanitize(obj, role: str = "public"):
    """Strip private fields + redact secret-looking strings for public role."""
    if isinstance(obj, dict):
        return {k: sanitize(v, role) for k, v in obj.items()
                if role != "public" or k.lower() not in _PRIVATE_FIELDS}
    if isinstance(obj, list):
        return [sanitize(v, role) for v in obj]
    if isinstance(obj, str) and role == "public":
        return redact_secrets(obj)
    return obj


class EvidencePortal:
    def __init__(self, root=None, claims=None, ledger=None,
                 reviewer_statements=None, coi=None, retractions=None,
                 reproductions=None, reports=None):
        self.claims = claims if claims is not None else load_claims(root)
        self.ledger = ledger if ledger is not None else load_ledger(root)
        self.reviewer_statements = reviewer_statements or []
        self.coi = coi or []
        self.retractions = retractions or [
            {"claim_id": c["claim_id"], "status": c.get("status")}
            for c in self.claims if c.get("status") in ("RETRACTED",)]
        self.reproductions = reproductions or []
        self.reports = reports or []

    # ------------------------------------------------------------- data views
    def projects(self, role="public"):
        repos = sorted({c.get("repository", "?") for c in self.claims})
        return sanitize([{"project": r,
                          "claims": sum(1 for c in self.claims
                                        if c.get("repository") == r),
                          "ledger_records": sum(1 for x in self.ledger
                                                if x.get("repository") == r)}
                         for r in repos], role)

    def claim_registry(self, role="public"):
        return sanitize(self.claims, role)

    def experiment_history(self, role="public"):
        rows = [{"experiment_id": r.get("experiment_id"), "claim_id": r.get("claim_id"),
                 "repository": r.get("repository"), "status": r.get("status"),
                 "evidence_level": r.get("evidence_level"),
                 "timestamp": r.get("timestamp"), "reviewer": r.get("reviewer"),
                 "limitations": r.get("limitations")} for r in self.ledger]
        return sanitize(rows, role)

    def benchmarks(self, role="public"):
        ids = sorted({c.get("benchmark_id") for c in self.claims if c.get("benchmark_id")})
        return sanitize([{"benchmark_id": b,
                          "claims": [c["claim_id"] for c in self.claims
                                     if c.get("benchmark_id") == b]} for b in ids], role)

    def ledger_view(self, role="public"):
        chain = verify_chain(self.ledger)
        return sanitize({"records": len(self.ledger), "chain": chain,
                         "status_counts": dict(Counter(r.get("status")
                                                       for r in self.ledger)),
                         "head_hash": chain.get("head_hash")}, role)

    def section_data(self, section: str, role: str = "public"):
        if section not in SECTIONS:
            raise ValueError(f"unknown portal section {section}; expected {SECTIONS}")
        if role == "public" and not authorize("public", "read_public"):
            raise PermissionError("public role lacks read_public")
        data = {"projects": self.projects, "claims": self.claim_registry,
                "experiments": self.experiment_history,
                "benchmarks": self.benchmarks, "ledger": self.ledger_view,
                "reproductions": lambda role: sanitize(self.reproductions, role),
                "reports": lambda role: sanitize(self.reports, role),
                "reviewer_statements": lambda role: sanitize(self.reviewer_statements, role),
                "coi": lambda role: sanitize(self.coi, role),
                "retractions": lambda role: sanitize(self.retractions, role)}
        return data[section](role)

    # --------------------------------------------------------------- rendering
    def render_html(self, section: str = "claims", role: str = "public") -> str:
        data = self.section_data(section, role)
        nav = " · ".join(f'<a href="?section={s}">{s}</a>' for s in SECTIONS)
        body = html.escape(json.dumps(data, indent=2, ensure_ascii=False, default=str))
        return (f"<!DOCTYPE html><html><head><meta charset='utf-8'>"
                f"<title>NIRL Evidence Portal — {html.escape(section)}</title></head>"
                f"<body><h1>NIRL Evidence Portal</h1><nav>{nav}</nav>"
                f"<h2>{html.escape(section)}</h2><pre>{body}</pre>"
                f"<footer>Read-only view of evidence/claims.json + signed ledger. "
                f"Role: {html.escape(role)}.</footer></body></html>")

    def summary(self, role="public") -> dict:
        return sanitize({
            "claims": len(self.claims),
            "claim_status": dict(Counter(c.get("status") for c in self.claims)),
            "evidence_levels": dict(Counter(c.get("evidence_level") for c in self.claims)),
            "ledger_records": len(self.ledger),
            "ledger_status": dict(Counter(r.get("status") for r in self.ledger)),
            "chain_valid": verify_chain(self.ledger)["valid"],
            "sections": SECTIONS}, role)


class PublicEvidencePortal(EvidencePortal):
    """Public-facing portal: role is pinned to public, no private access."""

    def section_data(self, section: str, role: str = "public"):
        return super().section_data(section, role="public")

    def render_html(self, section: str = "claims", role: str = "public") -> str:
        return super().render_html(section, role="public")
