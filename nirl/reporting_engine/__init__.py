"""Reporting engine (NIRL v3.1): markdown + JSON reports from real data
(evidence/claims.json + signed ledger, read-only). Limitations and negative
results are always included — a report that hides FAILs is a bug here."""
from __future__ import annotations

import json
import time
from collections import Counter

from nirl.evidence_engine import load_claims, load_ledger, verify_chain
from nirl.evidence_portal import sanitize


def build_report(root=None, claims=None, ledger=None, title="NIRL evidence report") -> dict:
    claims = claims if claims is not None else load_claims(root)
    ledger = ledger if ledger is not None else load_ledger(root)
    chain = verify_chain(ledger)
    return sanitize({
        "title": title,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "claims_total": len(claims),
        "claim_status": dict(Counter(c.get("status") for c in claims)),
        "evidence_levels": dict(Counter(c.get("evidence_level") for c in claims)),
        "ledger_records": len(ledger),
        "ledger_status": dict(Counter(r.get("status") for r in ledger)),
        "chain_valid": chain["valid"],
        "head_hash": chain.get("head_hash"),
        "negative_results": [
            {"claim_id": c["claim_id"], "status": c.get("status"),
             "result": c.get("result"), "limitations": c.get("limitations")}
            for c in claims if c.get("status") in ("REJECTED", "NOT_RUN")],
        "claims": [{"claim_id": c["claim_id"], "repository": c.get("repository"),
                    "status": c.get("status"),
                    "evidence_level": c.get("evidence_level"),
                    "result": c.get("result"),
                    "limitations": c.get("limitations")} for c in claims],
    })


def report_json(**kwargs) -> str:
    return json.dumps(build_report(**kwargs), indent=2, ensure_ascii=False)


def report_markdown(**kwargs) -> str:
    r = build_report(**kwargs)
    lines = [f"# {r['title']}", "",
             f"Generated: {r['generated']} (from evidence/claims.json + signed ledger, read-only)",
             "",
             f"- Claims: {r['claims_total']} — status {r['claim_status']}, "
             f"evidence levels {r['evidence_levels']}",
             f"- Ledger records: {r['ledger_records']} — status {r['ledger_status']}",
             f"- Hash chain valid: {r['chain_valid']} (head `{str(r['head_hash'])[:16]}…`)",
             "", "## Claims", "",
             "| Claim | Repository | Status | Level | Result |",
             "|---|---|---|---|---|"]
    for c in r["claims"]:
        result = str(c["result"] or "").replace("|", "/")[:120]
        lines.append(f"| {c['claim_id']} | {c['repository']} | {c['status']} | "
                     f"{c['evidence_level']} | {result} |")
    lines += ["", "## Negative results & limitations (always disclosed)", ""]
    if r["negative_results"]:
        for n in r["negative_results"]:
            lines.append(f"- **{n['claim_id']}** ({n['status']}): {n['result']} "
                         f"— limitations: {n['limitations']}")
    else:
        lines.append("- None recorded.")
    lines += ["", "## Limitations of this report", "",
              "- Counts reflect the local signed ledger only; external anchoring "
              "and independent (E4) reproduction are tracked separately.",
              "- Evidence levels are as recorded; this report does not promote claims."]
    return "\n".join(lines) + "\n"
