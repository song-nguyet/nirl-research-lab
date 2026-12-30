"""Dashboard extension interface (NIRL v3.1).

The v3.0 dashboard (dashboard/app.py, 17 views) is untouched. This module
registers additional portal-backed views a host app can mount, and exposes
summary-card data rendered from real claims/ledger.
"""
from __future__ import annotations

from nirl.evidence_portal import SECTIONS, EvidencePortal

# v3.1 views layered on the existing 17; ids are namespaced to avoid clashes.
V31_VIEWS = [{"id": f"portal-{s}", "section": s, "title": s.replace("_", " ").title()}
             for s in SECTIONS]


class DashboardExtension:
    def __init__(self, portal: EvidencePortal | None = None, root=None):
        self.portal = portal or EvidencePortal(root=root)

    def views(self) -> list[dict]:
        return list(V31_VIEWS)

    def summary_cards(self) -> list[dict]:
        s = self.portal.summary()
        return [
            {"label": "Claims", "value": s["claims"], "detail": s["claim_status"]},
            {"label": "Ledger records", "value": s["ledger_records"],
             "detail": s["ledger_status"]},
            {"label": "Evidence levels", "value": s["evidence_levels"], "detail": {}},
            {"label": "Hash chain valid", "value": s["chain_valid"], "detail": {}},
        ]

    def render_view(self, view_id: str, role: str = "public") -> str:
        for view in V31_VIEWS:
            if view["id"] == view_id:
                return self.portal.render_html(view["section"], role=role)
        raise ValueError(f"unknown v3.1 dashboard view: {view_id}")
