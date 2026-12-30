"""Service layer: seeding from real evidence files (read-only), ledger
verification, report generation, benchmark execution, path safety.

Seed sources (never written): evidence/claims.json,
evidence/ledger/ledger.jsonl, evidence/manifests/scan.json.
Missing files are tolerated (empty seed) so a fresh deployment still boots.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth.security import ensure_roles
from ..database.models import (
    Benchmark, BenchmarkResult, Claim, EvidenceRecord, EvidenceSignature,
    Experiment, Report, Repository, RepositoryFile, RepositorySnapshot,
    Reviewer, utcnow,
)
from ..database.session import REPO_ROOT

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/]{0,255}$")


def evidence_dir() -> Path:
    return Path(os.environ.get("NIRL_EVIDENCE_DIR", REPO_ROOT / "evidence"))


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()


def validate_name(name: str) -> str:
    if not NAME_RE.match(name) or ".." in name or name.startswith("/") or "\\" in name:
        raise ValueError(f"invalid name: {name!r}")
    return name


def validate_repo_relative_path(path: str) -> Path:
    """Resolve a user-supplied path, refusing traversal outside the repo."""
    if not path or "\x00" in path:
        raise ValueError("empty path")
    candidate = (REPO_ROOT / path).resolve() if not Path(path).is_absolute() \
        else Path(path).resolve()
    if candidate != REPO_ROOT and REPO_ROOT not in candidate.parents:
        raise ValueError(f"path escapes repository root: {path!r}")
    return candidate


# ---------------------------------------------------------------- seeding
def _parse_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def seed_from_evidence(session: Session) -> dict:
    """Idempotent seed. Returns counts inserted on this call."""
    ensure_roles(session)
    counts = {"repositories": 0, "claims": 0, "evidence": 0, "benchmarks": 0}
    ev = evidence_dir()

    scan_file = ev / "manifests" / "scan.json"
    if scan_file.is_file():
        try:
            scan = json.loads(scan_file.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            scan = {}
        for entry in scan.get("scanned", []):
            full = entry.get("repository", "")
            short = full.split("/")[-1] if full else ""
            if not short:
                continue
            repo = session.scalar(select(Repository).where(Repository.name == short))
            if repo is None:
                repo = Repository(
                    name=short, full_name=full or None,
                    url=f"https://github.com/{full}" if "/" in full else None,
                    description=entry.get("description"),
                    default_branch=entry.get("default_branch"),
                    license=entry.get("license"), stars=entry.get("stars") or 0,
                    size_kb=entry.get("size_kb"),
                    metadata_json={"extensions": entry.get("extensions"),
                                   "has_readme": entry.get("has_readme"),
                                   "has_tests": entry.get("has_tests"),
                                   "has_ci": entry.get("has_ci")})
                session.add(repo)
                session.flush()
                counts["repositories"] += 1
            sha = entry.get("commit_sha")
            snap = session.scalar(select(RepositorySnapshot).where(
                RepositorySnapshot.repository_id == repo.id,
                RepositorySnapshot.commit_sha == sha))
            if snap is None:
                manifest = entry.get("manifest") or {}
                entries = manifest.get("entries", []) if isinstance(manifest, dict) else []
                snap = RepositorySnapshot(
                    repository_id=repo.id, commit_sha=sha,
                    commit_date=_parse_dt(entry.get("commit_date")),
                    file_count=entry.get("file_count") or len(entries),
                    manifest_hash=hashlib.sha256(canonical(entries)).hexdigest(),
                    manifest_json={"entry_count": len(entries)})
                session.add(snap)
                session.flush()
                for f in entries[:500]:  # cap rows per snapshot
                    if f.get("path"):
                        session.add(RepositoryFile(
                            snapshot_id=snap.id, path=f["path"],
                            size_bytes=f.get("size"),
                            git_blob_sha=f.get("git_blob_sha")))

    claims_file = ev / "claims.json"
    if claims_file.is_file():
        try:
            claims = json.loads(claims_file.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            claims = []
        for c in claims if isinstance(claims, list) else []:
            cid = c.get("claim_id")
            if not cid or session.scalar(
                    select(Claim).where(Claim.claim_id == cid)):
                continue
            repo = session.scalar(select(Repository).where(
                Repository.name == (c.get("repository") or "")))
            session.add(Claim(
                claim_id=cid, repository_id=repo.id if repo else None,
                repository_name=c.get("repository"),
                description=c.get("description") or "",
                commit_sha=c.get("commit"), methodology=c.get("methodology"),
                baselines_json=c.get("baselines"), dataset=c.get("dataset"),
                results=c.get("results"), limitations=c.get("limitations"),
                verdict=c.get("verdict"), evidence_level=c.get("evidence_level")))
            counts["claims"] += 1

    ledger_file = ev / "ledger" / "ledger.jsonl"
    if ledger_file.is_file():
        for line in ledger_file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            rhash = rec.get("record_hash")
            if rhash and session.scalar(select(EvidenceRecord).where(
                    EvidenceRecord.record_hash == rhash)):
                continue
            claim = session.scalar(select(Claim).where(
                Claim.claim_id == (rec.get("claim_id") or "")))
            exp = session.scalar(select(Experiment).where(
                Experiment.external_id == (rec.get("experiment_id") or "")))
            if exp is None and rec.get("experiment_id"):
                exp = Experiment(
                    external_id=rec["experiment_id"],
                    name=f"ledger:{rec.get('claim_id') or rec['experiment_id']}",
                    claim_id=claim.id if claim else None,
                    status="completed" if rec.get("status") == "PASS" else "failed",
                    command=rec.get("command"), random_seed=rec.get("random_seed"),
                    result_json=rec.get("raw_result"))
                session.add(exp)
                session.flush()
            evidence = EvidenceRecord(
                experiment_external_id=rec.get("experiment_id"),
                experiment_id=exp.id if exp else None,
                claim_ref=rec.get("claim_id"),
                repository_name=rec.get("repository"),
                status=rec.get("status"), evidence_level=rec.get("evidence_level"),
                command=rec.get("command"), raw_result_json=rec.get("raw_result"),
                record_json=rec, prev_hash=rec.get("prev_hash"),
                record_hash=rhash, recorded_at=_parse_dt(rec.get("timestamp")))
            session.add(evidence)
            session.flush()
            if rec.get("signature"):
                session.add(EvidenceSignature(
                    evidence_id=evidence.id, algorithm="ed25519",
                    public_key=rec.get("public_key"), signature=rec["signature"],
                    signer=rec.get("reviewer")))
            if rec.get("reviewer") and not session.scalar(
                    select(Reviewer).where(Reviewer.name == rec["reviewer"])):
                session.add(Reviewer(name=rec["reviewer"],
                                     public_key=rec.get("public_key")))
            counts["evidence"] += 1

    for name, category in (("hrr-capacity", "holoneuralese"),
                           ("crypto-rfc-vectors", "neuralese-sdk"),
                           ("ucb-privacy-attacks", "universal-cognitive-bus")):
        if not session.scalar(select(Benchmark).where(Benchmark.name == name)):
            session.add(Benchmark(name=name, category=category,
                                  description=f"Seeded NIRL benchmark suite: {name}"))
            counts["benchmarks"] += 1
    session.commit()
    return counts


# ------------------------------------------------------------- verification
def verify_ledger_file(path: Path | None = None) -> dict:
    """Recompute the SHA-256 hash chain (+ Ed25519 if core module present)."""
    path = path or (evidence_dir() / "ledger" / "ledger.jsonl")
    if not path.is_file():
        return {"valid": False, "records": 0, "errors": [f"ledger not found: {path}"],
                "head_hash": None, "signatures_checked": 0}
    ed25519 = None
    try:  # optional: reuse the lab's own verifier, read-only import
        sys.path.insert(0, str(REPO_ROOT)) if str(REPO_ROOT) not in sys.path else None
        from core.evidence_engine import ed25519 as _ed  # type: ignore
        ed25519 = _ed
    except Exception:
        ed25519 = None
    errors, prev, count, sig_checked = [], "0" * 64, 0, 0
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        count += 1
        try:
            rec = json.loads(line)
        except ValueError:
            errors.append(f"record {i}: invalid JSON")
            continue
        if rec.get("prev_hash") != prev:
            errors.append(f"record {i}: prev_hash mismatch (chain broken)")
        body = {k: v for k, v in rec.items()
                if k not in ("record_hash", "signature", "public_key")}
        if hashlib.sha256(canonical(body)).hexdigest() != rec.get("record_hash"):
            errors.append(f"record {i}: record_hash mismatch (content altered)")
        if rec.get("signature") and rec.get("public_key") and ed25519 is not None:
            sig_checked += 1
            try:
                ok = ed25519.verify(bytes.fromhex(rec["public_key"]),
                                    bytes.fromhex(rec["record_hash"]),
                                    bytes.fromhex(rec["signature"]))
            except Exception:
                ok = False
            if not ok:
                errors.append(f"record {i}: signature invalid")
        prev = rec.get("record_hash", prev)
    return {"valid": not errors, "records": count, "errors": errors,
            "head_hash": prev, "signatures_checked": sig_checked}


# ------------------------------------------------------------------ actions
def run_benchmark(session: Session, name: str, iterations: int = 2000) -> BenchmarkResult:
    """Deterministic micro-benchmark (SHA-256 throughput); real measurement."""
    validate_name(name)
    iterations = max(1, min(int(iterations), 200_000))
    bench = session.scalar(select(Benchmark).where(Benchmark.name == name))
    if bench is None:
        bench = Benchmark(name=name, category="adhoc",
                          description="Created via POST /benchmarks/run")
        session.add(bench)
        session.flush()
    digest, started = "nirl", time.perf_counter()
    for _ in range(iterations):
        digest = hashlib.sha256(digest.encode()).hexdigest()
    duration = time.perf_counter() - started
    result = BenchmarkResult(
        benchmark_id=bench.id, status="PASS", duration_seconds=duration,
        metrics_json={"iterations": iterations, "digest": digest,
                      "hashes_per_second": round(iterations / duration, 1)
                      if duration > 0 else None})
    session.add(result)
    session.commit()
    session.refresh(result)
    return result


def generate_report(session: Session, title: str, report_type: str = "overall") -> Report:
    counts = {
        "repositories": session.scalar(select(func.count(Repository.id))) or 0,
        "claims": session.scalar(select(func.count(Claim.id))) or 0,
        "experiments": session.scalar(select(func.count(Experiment.id))) or 0,
        "evidence_records": session.scalar(select(func.count(EvidenceRecord.id))) or 0,
        "claims_by_verdict": dict(session.execute(
            select(Claim.verdict, func.count(Claim.id)).group_by(Claim.verdict)).all()),
    }
    lines = [f"# {title}", "",
             f"Generated (UTC): {utcnow().isoformat()}", "",
             f"- Repositories: {counts['repositories']}",
             f"- Claims: {counts['claims']}  (by verdict: {counts['claims_by_verdict']})",
             f"- Experiments: {counts['experiments']}",
             f"- Evidence records: {counts['evidence_records']}", "",
             "## Claims", ""]
    for claim in session.scalars(select(Claim).order_by(Claim.claim_id)):
        lines.append(f"- **{claim.claim_id}** [{claim.evidence_level or '?'}] "
                     f"{claim.verdict or 'UNDECIDED'} — {claim.description}")
    report = Report(title=title, report_type=report_type, status="generated",
                    content_markdown="\n".join(lines) + "\n",
                    summary_json=counts, generated_at=utcnow())
    session.add(report)
    session.commit()
    session.refresh(report)
    return report


def system_resources() -> dict:
    resources: dict = {
        "platform": platform.platform(), "python": sys.version.split()[0],
        "machine": platform.machine(), "cpu_count": os.cpu_count(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    try:
        load1, load5, load15 = os.getloadavg()
        resources["load_average"] = [load1, load5, load15]
    except (OSError, AttributeError):
        resources["load_average"] = None
    try:  # Linux /proc, best-effort
        mem = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            if key in ("MemTotal", "MemAvailable"):
                mem[key] = int(rest.split()[0]) * 1024
        resources["memory_total_bytes"] = mem.get("MemTotal")
        resources["memory_available_bytes"] = mem.get("MemAvailable")
    except (OSError, ValueError, IndexError):
        resources["memory_total_bytes"] = None
        resources["memory_available_bytes"] = None
    return resources


# -------------------------------------------------------------- serializers
def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


def repo_out(r: Repository) -> dict:
    return {"id": r.id, "name": r.name, "full_name": r.full_name, "url": r.url,
            "description": r.description, "default_branch": r.default_branch,
            "license": r.license, "language": r.language, "stars": r.stars,
            "size_kb": r.size_kb, "metadata": r.metadata_json,
            "created_at": _iso(r.created_at), "updated_at": _iso(r.updated_at)}


def claim_out(c: Claim) -> dict:
    return {"id": c.id, "claim_id": c.claim_id, "repository": c.repository_name,
            "repository_id": c.repository_id, "description": c.description,
            "commit": c.commit_sha, "methodology": c.methodology,
            "baselines": c.baselines_json, "dataset": c.dataset,
            "results": c.results, "limitations": c.limitations,
            "verdict": c.verdict, "evidence_level": c.evidence_level,
            "created_at": _iso(c.created_at), "updated_at": _iso(c.updated_at)}


def experiment_out(e: Experiment) -> dict:
    return {"id": e.id, "external_id": e.external_id, "name": e.name,
            "claim_id": e.claim_id, "repository_id": e.repository_id,
            "status": e.status, "command": e.command, "config": e.config_json,
            "random_seed": e.random_seed, "timeout_seconds": e.timeout_seconds,
            "result": e.result_json, "error": e.error,
            "started_at": _iso(e.started_at), "finished_at": _iso(e.finished_at),
            "created_at": _iso(e.created_at), "updated_at": _iso(e.updated_at)}


def evidence_out(e: EvidenceRecord) -> dict:
    return {"id": e.id, "experiment_id": e.experiment_external_id,
            "experiment_db_id": e.experiment_id, "claim_id": e.claim_ref,
            "repository": e.repository_name, "status": e.status,
            "evidence_level": e.evidence_level, "command": e.command,
            "raw_result": e.raw_result_json, "prev_hash": e.prev_hash,
            "record_hash": e.record_hash, "recorded_at": _iso(e.recorded_at),
            "signatures": [{"algorithm": s.algorithm, "public_key": s.public_key,
                            "signature": s.signature, "signer": s.signer}
                           for s in e.signatures]}


def report_out(r: Report, include_content: bool = False) -> dict:
    out = {"id": r.id, "title": r.title, "report_type": r.report_type,
           "repository_id": r.repository_id, "status": r.status,
           "summary": r.summary_json, "generated_at": _iso(r.generated_at),
           "created_at": _iso(r.created_at)}
    if include_content:
        out["content_markdown"] = r.content_markdown
    return out


def benchmark_out(session: Session, b: Benchmark) -> dict:
    latest = session.scalar(select(BenchmarkResult).where(
        BenchmarkResult.benchmark_id == b.id)
        .order_by(BenchmarkResult.id.desc()))
    return {"id": b.id, "name": b.name, "description": b.description,
            "category": b.category, "config": b.config_json,
            "result_count": session.scalar(select(func.count(BenchmarkResult.id))
                                           .where(BenchmarkResult.benchmark_id == b.id)) or 0,
            "latest_result": None if latest is None else {
                "id": latest.id, "status": latest.status,
                "metrics": latest.metrics_json,
                "duration_seconds": latest.duration_seconds,
                "created_at": _iso(latest.created_at)}}
