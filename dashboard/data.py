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
