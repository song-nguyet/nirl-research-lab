"""Data layer for the NIRL V2 dashboard: reads real evidence files, no writes.

Sources (all read-only): evidence/claims.json, evidence/ledger/ledger.jsonl,
evidence/manifests/scan.json, FINDINGS.md, reports/*.md.
Missing/corrupt files degrade to empty lists instead of crashing the UI;
the System Settings view surfaces which sources are present.
"""
from __future__ import annotations

import json
import os
import platform
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("NIRL_ROOT", Path(__file__).resolve().parent.parent))
CLAIMS_PATH = ROOT / "evidence" / "claims.json"
LEDGER_PATH = ROOT / "evidence" / "ledger" / "ledger.jsonl"
SCAN_PATH = ROOT / "evidence" / "manifests" / "scan.json"
FINDINGS_PATH = ROOT / "FINDINGS.md"
REPORTS_DIR = ROOT / "reports"
THREAT_MODEL_PATH = ROOT / "security" / "THREAT-MODEL.md"

_FINDING_RE = re.compile(
    r"^\|\s*(F-\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|",
    re.MULTILINE,
)


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def claims() -> list[dict[str, Any]]:
    data = _load_json(CLAIMS_PATH, [])
    return data if isinstance(data, list) else []


def ledger() -> list[dict[str, Any]]:
    try:
        lines = LEDGER_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for line in lines:
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def scan() -> dict[str, Any]:
    data = _load_json(SCAN_PATH, {})
    return data if isinstance(data, dict) else {}


def repositories() -> list[dict[str, Any]]:
    out = []
    for s in scan().get("scanned", []):
        manifest = s.get("manifest") or {}
        out.append({
            "repository": s.get("repository", ""),
            "name": str(s.get("repository", "")).split("/")[-1],
            "description": s.get("description", ""),
            "default_branch": s.get("default_branch", ""),
            "commit_sha": s.get("commit_sha", ""),
            "commit_date": s.get("commit_date", ""),
            "license": s.get("license", ""),
            "stars": s.get("stars", 0),
            "size_kb": s.get("size_kb", 0),
            "file_count": s.get("file_count", 0),
            "extensions": s.get("extensions", {}),
            "has_readme": bool(s.get("has_readme")),
            "has_tests": bool(s.get("has_tests")),
            "has_ci": bool(s.get("has_ci")),
            "manifest_sha256": manifest.get("manifest_sha256", ""),
            "manifest_entries": len(manifest.get("entries", [])),
        })
    return out


def findings() -> list[dict[str, Any]]:
    try:
        text = FINDINGS_PATH.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for fid, severity, repo, title, basis in _FINDING_RE.findall(text):
        out.append({
            "finding_id": fid,
            "severity": severity.strip().rstrip("*"),
            "severity_note": "conditional" if "*" in severity else "",
            "repository": repo.strip(),
            "title": title.strip(),
            "basis": basis.strip(),
        })
    return out


def _flatten_numbers(prefix: str, value: Any, out: dict[str, float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        out[prefix] = float(value)
    elif isinstance(value, dict):
        for k, v in value.items():
            _flatten_numbers(f"{prefix}.{k}" if prefix else str(k), v, out)


def benchmarks() -> list[dict[str, Any]]:
    """Benchmark rows derived from ledger raw_result numeric metrics."""
    rows: list[dict[str, Any]] = []
    for rec in ledger():
        metrics: dict[str, float] = {}
        _flatten_numbers("", rec.get("raw_result") or {}, metrics)
        for metric, value in sorted(metrics.items()):
            rows.append({
                "experiment_id": rec.get("experiment_id", ""),
                "claim_id": rec.get("claim_id", ""),
                "repository": rec.get("repository", ""),
                "metric": metric,
                "value": value,
                "status": rec.get("status", ""),
                "evidence_level": rec.get("evidence_level", ""),
                "timestamp": rec.get("timestamp", ""),
            })
    return rows


def experiments() -> list[dict[str, Any]]:
    return [{
        "experiment_id": r.get("experiment_id", ""),
        "claim_id": r.get("claim_id", ""),
        "repository": r.get("repository", ""),
        "command": r.get("command", ""),
        "random_seed": r.get("random_seed"),
        "status": r.get("status", ""),
        "evidence_level": r.get("evidence_level", ""),
        "timestamp": r.get("timestamp", ""),
        "reviewer": r.get("reviewer", ""),
        "limitations": r.get("limitations", ""),
        "commit_sha": r.get("commit_sha"),
        "record_hash": r.get("record_hash", ""),
        "prev_hash": r.get("prev_hash", ""),
        "signed": bool(r.get("signature")),
    } for r in ledger()]


def reports() -> list[dict[str, Any]]:
    if not REPORTS_DIR.is_dir():
        return []
    out = []
    for p in sorted(REPORTS_DIR.glob("*.md")):
        st = p.stat()
        out.append({"name": p.name, "size_bytes": st.st_size,
                    "modified_epoch": int(st.st_mtime)})
    return out


def report_text(name: str) -> str | None:
    """Read one report by bare filename; rejects path traversal."""
    if Path(name).name != name or not name.endswith(".md"):
        return None
    p = REPORTS_DIR / name
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return None


def security() -> dict[str, Any]:
    f = findings()
    led = ledger()
    return {
        "findings_by_severity": dict(Counter(x["severity"] for x in f)),
        "findings_by_repository": dict(Counter(x["repository"] for x in f)),
        "ledger_records": len(led),
        "ledger_signed_records": sum(1 for r in led if r.get("signature")),
        "ledger_head_hash": led[-1].get("record_hash", "") if led else "",
        "api_token_configured": bool(os.environ.get("NIRL_API_TOKEN")),
        "signing_seed_present_on_disk": (
            ROOT / "evidence" / "ledger" / "signing_seed.hex").exists(),
        "threat_model_present": THREAT_MODEL_PATH.exists(),
        "notes": [
            "SHA-256 chaining alone does not stop a full-ledger rewrite; "
            "anchor the head hash independently.",
            "Never mount SSH keys, GitHub tokens or the signing seed into "
            "the sandbox/dashboard containers.",
            "Set NIRL_API_TOKEN before exposing the dashboard beyond localhost.",
        ],
    }


def summary() -> dict[str, Any]:
    ev, cl, repos, f = ledger(), claims(), repositories(), findings()
    return {
        "repositories": len(repos),
        "claims": len(cl),
        "experiments": len(ev),
        "findings": len(f),
        "reports": len(reports()),
        "status": dict(Counter(e.get("status", "?") for e in ev)),
        "evidence_levels": dict(Counter(e.get("evidence_level", "?") for e in ev)),
        "claim_verdicts": dict(Counter(c.get("verdict", "?") for c in cl)),
        "findings_by_severity": dict(Counter(x["severity"] for x in f)),
        "repos": [{"repository": r["repository"],
                   "commit": str(r["commit_sha"])[:12],
                   "files": r["file_count"]} for r in repos],
    }


def settings() -> dict[str, Any]:
    """Non-secret runtime settings. Secret values are never returned."""
    sources = {
        "claims": CLAIMS_PATH, "ledger": LEDGER_PATH, "scan": SCAN_PATH,
        "findings": FINDINGS_PATH, "reports_dir": REPORTS_DIR,
    }
    return {
        "root": str(ROOT),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "host": os.environ.get("NIRL_HOST", "127.0.0.1"),
        "port": os.environ.get("NIRL_PORT", "8765"),
        "api_token_configured": bool(os.environ.get("NIRL_API_TOKEN")),
        "database_url_configured": bool(os.environ.get("DATABASE_URL")),
        "data_sources": {k: {"path": str(v), "exists": v.exists()}
                         for k, v in sources.items()},
    }


DATASETS: dict[str, Any] = {
    "repositories": repositories,
    "claims": claims,
    "findings": findings,
    "benchmarks": benchmarks,
    "experiments": experiments,
    "evidence": ledger,
    "reports": reports,
}


# ------------------------------------------------------------- V3 additions
# Read-only views over the same evidence files. Where no dedicated V3 data
# exists yet (preregistrations, COI declarations, red-team exercises) the
# status is reported as NOT_RUN instead of inventing rows.
GRAPH_PATH = ROOT / "evidence" / "claim-graph-v3.json"
PREREG_DIR = ROOT / "evidence" / "preregistrations"
REVIEW_PATH = ROOT / "evidence" / "reviews-v3.json"


def claims_v3() -> list[dict[str, Any]]:
    """All 22 V2 claims migrated to ClaimV3 (missing fields stay None)."""
    try:
        from core.claim_intelligence.schema import migrate_v2_claims
        return [c.to_dict() for c in migrate_v2_claims(claims())]
    except Exception:  # core package unavailable: degrade, don't crash UI
        return []


def claim_graph() -> dict[str, Any]:
    """Exported graph if present, else built in memory from evidence."""
    data = _load_json(GRAPH_PATH, None)
    if isinstance(data, dict) and data.get("nodes"):
        return data
    try:
        from core.claim_intelligence.graph import build_from_repo
        return build_from_repo(ROOT)
    except Exception as exc:
        return {"status": "NOT_RUN", "reason": f"graph unavailable: {exc}",
                "nodes": [], "edges": [], "findings": {}, "counts": {}}


def _claims_in(categories: set[str]) -> list[dict[str, Any]]:
    return [c for c in claims() if c.get("claim_category") in categories]


def mathematical_center() -> dict[str, Any]:
    try:
        from core.mathematical_engine.lean_backend import lean_capabilities
        from core.mathematical_engine.symbolic import capabilities
        caps, lean = capabilities(), lean_capabilities()
    except Exception as exc:
        caps, lean = {"error": str(exc)}, {"status": "NOT_RUN"}
    math_claims = _claims_in({"mathematics", "physics"})
    return {
        "capabilities": caps,
        "lean": lean,
        "formal_proof_status": lean.get("status", "NOT_RUN"),
        "claims": [{"claim_id": c["claim_id"], "repository": c["repository"],
                    "verdict": c.get("verdict"), "category": c.get("claim_category"),
                    "result": c.get("result")} for c in math_claims],
        "note": "Symbolic reduction (SymPy) is labelled formal_proof only "
                "for exact lhs-rhs=0; kernel-checked Lean proof is NOT_RUN "
                "until lean is installed. Sampled checks are empirical.",
    }


def security_red_team() -> dict[str, Any]:
    sec_claims = _claims_in({"security", "cryptography", "steganography"})
    return {
        "security": security(),
        "claims": [{"claim_id": c["claim_id"], "repository": c["repository"],
                    "verdict": c.get("verdict"), "category": c.get("claim_category"),
                    "result": c.get("result")} for c in sec_claims],
        "findings": findings(),
        "red_team_exercises": {"status": "NOT_RUN",
                               "reason": "no dedicated red-team exercise "
                                         "records in evidence/ yet; findings "
                                         "and security claims above are the "
                                         "real current data"},
    }


def privacy_center() -> dict[str, Any]:
    priv = [c for c in claims()
            if c.get("claim_category") == "privacy"
            or "privacy" in str(c.get("claim_title", "")).lower()
            or "leakage" in str(c.get("claim_id", "")).lower()
            or "anonym" in str(c.get("claim_title", "")).lower()]
    rel_findings = [f for f in findings()
                    if any(w in (f["title"] + f["repository"]).lower()
                           for w in ("privacy", "token", "leak", "stego",
                                     "universal-cognitive-bus"))]
    return {
        "claims": [{"claim_id": c["claim_id"], "repository": c["repository"],
                    "verdict": c.get("verdict"), "result": c.get("result"),
                    "limitations": c.get("limitations")} for c in priv],
        "findings": rel_findings,
        "dedicated_privacy_tests": {
            "status": "NOT_RUN",
            "reason": "no differential-privacy / membership-inference test "
                      "records in the ledger yet; UCB rotation is assessed "
                      "as obfuscation+redaction, not privacy (see FINDINGS)"},
    }


def reproduction_center() -> dict[str, Any]:
    led = ledger()
    gaps = {k: sum(1 for r in led if r.get(k) is None)
            for k in ("commit_sha", "dataset_hash", "model_hash", "source_hash")}
    # Omega records carry reviewer=None (no reviewer yet): that is absence
    # of review, NOT a non-lab reviewer. Only named reviewers count.
    reviewers = sorted({str(r.get("reviewer")) for r in led if r.get("reviewer")})
    return {
        "ledger_records": len(led),
        "signed_records": sum(1 for r in led if r.get("signature")),
        "status": dict(Counter(r.get("status", "?") for r in led)),
        "evidence_levels": dict(Counter(r.get("evidence_level", "?") for r in led)),
        "seeds": dict(Counter(str(r.get("random_seed")) for r in led)),
        "missing_hash_counts": gaps,
        "reviewers": reviewers,
        "independent_reproduction": {
            "status": "NOT_RUN" if all(str(r).startswith("nirl-lab") for r in reviewers) else "PARTIAL",
            "reason": "every ledger record is reviewer=nirl-lab; no "
                      "independent (E4) reproduction on record yet"
                      if all(str(r).startswith("nirl-lab") for r in reviewers) else
                      "non-lab reviewers present in ledger"},
        "experiments": experiments(),
    }


def reviewer_portal() -> dict[str, Any]:
    registry = _load_json(REVIEW_PATH, None)
    if isinstance(registry, dict) and registry.get("reviewers"):
        return {"status": "ACTIVE", **registry}
    return {
        "status": "NOT_RUN",
        "reason": "no reviewer registrations / COI declarations on file "
                  "(evidence/reviews-v3.json absent); all 22 claims carry "
                  "reviewer=nirl-lab, i.e. author-side lab review only",
        "claim_reviewers": dict(Counter(c.get("reviewer", "?") for c in claims())),
        "policy": "COI declaration required ('none' is valid); author-run "
                  "and conflicted reviews cap at E3; only independent "
                  "conflict-free reproduction reaches E4. See docs/REVIEW-V3.md",
        "disputes": [],
    }


def preregistration_center() -> dict[str, Any]:
    files = sorted(PREREG_DIR.glob("*.json")) if PREREG_DIR.is_dir() else []
    enforced = [c["claim_id"] for c in claims()
                if str(c.get("evidence_level", "E0")) in ("E2", "E3", "E4")]
    return {
        "status": "ACTIVE" if files else "NOT_RUN",
        "preregistrations_on_file": [f.name for f in files],
        "claims_at_enforced_levels": enforced,
        "rule": "E2/E3/E4 experiments are blocked (INVALID_RUN) without a "
                "complete preregistration whose hash matches its content "
                "and whose timestamp predates the experiment",
        "reason": None if files else
                  "no preregistrations registered yet; current claims are "
                  "E0/E1 so nothing is retroactively invalidated",
    }


DATASETS["claims_v3"] = claims_v3
