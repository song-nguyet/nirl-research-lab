"""NIRL V2 FastAPI application — spec section 10 endpoints.

Run:  uvicorn backend.api.main:app
Env:  NIRL_DATABASE_URL (default sqlite:///<repo>/backend/nirl.db; PostgreSQL URL ok)
      NIRL_API_TOKEN    (bootstrap admin Bearer token for POST endpoints)
      NIRL_RATE_LIMIT_PER_MINUTE (default 120)
      NIRL_EVIDENCE_DIR (default <repo>/evidence, read-only seed source)

GET endpoints are public (rate-limited); POST endpoints require a Bearer
token with role admin or reviewer (env token or users-table token).
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..auth.middleware import AuditMiddleware, RateLimitMiddleware
from ..auth.security import Principal, require_write
from ..database.models import (
    ALL_TABLES, Benchmark, Claim, EvidenceRecord, Experiment, Report,
    Repository, RepositoryFile, RepositorySnapshot, utcnow,
)
from ..database.session import database_url, init_db, make_engine, make_session_factory
from ..services import services as svc
from ..workers import runner
from .schemas import (
    BenchmarkRunRequest, ClaimCreate, EvidenceVerifyRequest, ExperimentCreate,
    ReportGenerateRequest, RepositoryCreate, ScanRequest,
)

VERSION = "2.0.0"


def _error(status: int, code: str, message) -> JSONResponse:
    return JSONResponse(status_code=status,
                        content={"error": {"code": code, "message": message}})


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404,
                         detail={"code": "not_found", "message": f"{what} not found"})


def create_app(db_url: str | None = None, api_token: str | None = None,
               rate_limit_per_minute: int | None = None,
               seed: bool = True) -> FastAPI:
    url = database_url(db_url)
    engine = make_engine(url)
    init_db(engine)
    factory = make_session_factory(engine)
    if seed:
        with factory() as session:
            svc.seed_from_evidence(session)

    app = FastAPI(title="NIRL Research Lab API", version=VERSION,
                  description="Independent audit lab for the Neuralese ecosystem.")
    app.state.engine = engine
    app.state.session_factory = factory
    app.state.database_url = url
    app.state.api_token = api_token if api_token is not None \
        else os.environ.get("NIRL_API_TOKEN")

    app.add_middleware(AuditMiddleware)
    app.add_middleware(RateLimitMiddleware, limit_per_minute=rate_limit_per_minute)

    @app.exception_handler(HTTPException)
    async def _http_exc(_request, exc: HTTPException):
        detail = exc.detail if isinstance(exc.detail, dict) else {
            "code": "http_error", "message": str(exc.detail)}
        return _error(exc.status_code, detail.get("code", "http_error"),
                      detail.get("message", ""))

    @app.exception_handler(RequestValidationError)
    async def _validation_exc(_request, exc: RequestValidationError):
        return _error(422, "validation_error",
                      [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()])

    def db(request: Request):
        with request.app.state.session_factory() as session:
            yield session

    # ------------------------------------------------------------ health/system
    @app.get("/api/v1/health", tags=["system"])
    def health():
        return {"status": "ok", "service": "nirl-backend", "version": VERSION,
                "timestamp": utcnow().isoformat()}

    @app.get("/api/v1/system/status", tags=["system"])
    def system_status(session=Depends(db)):
        counts = {}
        for model, key in ((Repository, "repositories"), (Claim, "claims"),
                           (Experiment, "experiments"),
                           (EvidenceRecord, "evidence_records"),
                           (Benchmark, "benchmarks"), (Report, "reports")):
            counts[key] = session.scalar(select(func.count(model.id))) or 0
        return {"status": "ok", "version": VERSION,
                "database": "postgresql" if url.startswith("postgresql") else "sqlite",
                "tables": len(ALL_TABLES), "counts": counts,
                "timestamp": utcnow().isoformat()}

    @app.get("/api/v1/system/resources", tags=["system"])
    def system_resources():
        return svc.system_resources()

    # ------------------------------------------------------------ repositories
    @app.get("/api/v1/repositories", tags=["repositories"])
    def list_repositories(session=Depends(db),
                          limit: int = Query(100, ge=1, le=1000),
                          offset: int = Query(0, ge=0)):
        rows = session.scalars(select(Repository).order_by(Repository.name)
                               .limit(limit).offset(offset)).all()
        total = session.scalar(select(func.count(Repository.id))) or 0
        return {"items": [svc.repo_out(r) for r in rows], "total": total}

    @app.post("/api/v1/repositories", status_code=201, tags=["repositories"])
    def create_repository(payload: RepositoryCreate, session=Depends(db),
                          _principal: Principal = Depends(require_write)):
        if session.scalar(select(Repository).where(Repository.name == payload.name)):
            raise HTTPException(status_code=409, detail={
                "code": "conflict", "message": f"repository exists: {payload.name}"})
        repo = Repository(**payload.model_dump())
        session.add(repo)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(status_code=409, detail={
                "code": "conflict", "message": "repository already exists"})
        session.refresh(repo)
        return svc.repo_out(repo)

    @app.post("/api/v1/repositories/scan", tags=["repositories"])
    def scan_repositories(payload: ScanRequest | None = None, session=Depends(db),
                          _principal: Principal = Depends(require_write)):
        if payload and payload.path:
            try:
                target = svc.validate_repo_relative_path(payload.path)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail={
                    "code": "invalid_path", "message": str(exc)})
            if not target.is_dir():
                raise _not_found(f"directory {payload.path}")
            files = [p for p in sorted(target.rglob("*"))
                     if p.is_file() and "__pycache__" not in p.parts][:2000]
            manifest_hash = hashlib.sha256()
            entries = []
            for p in files:
                rel = str(p.relative_to(target))
                digest = hashlib.sha256(p.read_bytes()).hexdigest()
                manifest_hash.update(f"{rel}:{digest}\n".encode())
                entries.append((rel, p.stat().st_size, digest))
            name = target.name
            repo = session.scalar(select(Repository).where(Repository.name == name))
            if repo is None:
                repo = Repository(name=name)
                session.add(repo)
                session.flush()
            snap = RepositorySnapshot(
                repository_id=repo.id, commit_sha=None, file_count=len(entries),
                manifest_hash=manifest_hash.hexdigest(),
                manifest_json={"source_path": payload.path})
            session.add(snap)
            session.flush()
            for rel, size, digest in entries:
                session.add(RepositoryFile(snapshot_id=snap.id, path=rel,
                                           size_bytes=size, sha256=digest))
            session.commit()
            return {"scanned_path": payload.path, "repository": svc.repo_out(repo),
                    "snapshot_id": snap.id, "file_count": len(entries),
                    "manifest_hash": snap.manifest_hash}
        counts = svc.seed_from_evidence(session)
        total = session.scalar(select(func.count(Repository.id))) or 0
        return {"source": "evidence/manifests/scan.json", "inserted": counts,
                "total_repositories": total}

    @app.get("/api/v1/repositories/{repo_id}", tags=["repositories"])
    def get_repository(repo_id: str, session=Depends(db)):
        repo = None
        if repo_id.isdigit():
            repo = session.get(Repository, int(repo_id))
        if repo is None:
            repo = session.scalar(select(Repository).where(
                (Repository.name == repo_id) | (Repository.full_name == repo_id)))
        if repo is None:
            raise _not_found(f"repository {repo_id}")
        out = svc.repo_out(repo)
        out["snapshots"] = [{
            "id": s.id, "commit_sha": s.commit_sha, "file_count": s.file_count,
            "manifest_hash": s.manifest_hash,
            "commit_date": s.commit_date.isoformat() if s.commit_date else None}
            for s in repo.snapshots]
        out["claims"] = [c.claim_id for c in repo.claims]
        return out

    # ------------------------------------------------------------ claims
    @app.get("/api/v1/claims", tags=["claims"])
    def list_claims(session=Depends(db), limit: int = Query(100, ge=1, le=1000),
                    offset: int = Query(0, ge=0)):
        rows = session.scalars(select(Claim).order_by(Claim.claim_id)
                               .limit(limit).offset(offset)).all()
        total = session.scalar(select(func.count(Claim.id))) or 0
        return {"items": [svc.claim_out(c) for c in rows], "total": total}

    @app.post("/api/v1/claims", status_code=201, tags=["claims"])
    def create_claim(payload: ClaimCreate, session=Depends(db),
                     _principal: Principal = Depends(require_write)):
        if session.scalar(select(Claim).where(Claim.claim_id == payload.claim_id)):
            raise HTTPException(status_code=409, detail={
                "code": "conflict", "message": f"claim exists: {payload.claim_id}"})
        data = payload.model_dump()
        repo_name = data.pop("repository")
        commit = data.pop("commit")
        repo = session.scalar(select(Repository).where(
            Repository.name == (repo_name or ""))) if repo_name else None
        claim = Claim(repository_name=repo_name, commit_sha=commit,
                      repository_id=repo.id if repo else None,
                      baselines_json=data.pop("baselines"), **data)
        session.add(claim)
        session.commit()
        session.refresh(claim)
        return svc.claim_out(claim)

    @app.get("/api/v1/claims/{claim_id}", tags=["claims"])
    def get_claim(claim_id: str, session=Depends(db)):
        claim = session.scalar(select(Claim).where(Claim.claim_id == claim_id))
        if claim is None and claim_id.isdigit():
            claim = session.get(Claim, int(claim_id))
        if claim is None:
            raise _not_found(f"claim {claim_id}")
        return svc.claim_out(claim)

    # ------------------------------------------------------------ experiments
    @app.post("/api/v1/experiments", status_code=201, tags=["experiments"])
    def create_experiment(payload: ExperimentCreate, session=Depends(db),
                          _principal: Principal = Depends(require_write)):
        claim = session.scalar(select(Claim).where(
            Claim.claim_id == (payload.claim_id or ""))) if payload.claim_id else None
        if payload.claim_id and claim is None:
            raise _not_found(f"claim {payload.claim_id}")
        repo = session.scalar(select(Repository).where(
            Repository.name == (payload.repository or ""))) if payload.repository else None
        exp = Experiment(name=payload.name, claim_id=claim.id if claim else None,
                         repository_id=repo.id if repo else None,
                         command=payload.command, config_json=payload.config,
                         random_seed=payload.random_seed,
                         timeout_seconds=payload.timeout_seconds, status="pending")
        session.add(exp)
        session.commit()
        session.refresh(exp)
        return svc.experiment_out(exp)

    @app.get("/api/v1/experiments", tags=["experiments"])
    def list_experiments(session=Depends(db), limit: int = Query(100, ge=1, le=1000),
                         offset: int = Query(0, ge=0)):
        rows = session.scalars(select(Experiment).order_by(Experiment.id.desc())
                               .limit(limit).offset(offset)).all()
        total = session.scalar(select(func.count(Experiment.id))) or 0
        return {"items": [svc.experiment_out(e) for e in rows], "total": total}

    def _get_experiment(session, exp_id: str) -> Experiment:
        exp = session.get(Experiment, int(exp_id)) if exp_id.isdigit() else None
        if exp is None:
            exp = session.scalar(select(Experiment).where(
                Experiment.external_id == exp_id))
        if exp is None:
            raise _not_found(f"experiment {exp_id}")
        return exp

    @app.get("/api/v1/experiments/{experiment_id}", tags=["experiments"])
    def get_experiment(experiment_id: str, session=Depends(db)):
        return svc.experiment_out(_get_experiment(session, experiment_id))

    @app.post("/api/v1/experiments/{experiment_id}/run", status_code=202,
              tags=["experiments"])
    def run_experiment(experiment_id: str, request: Request, session=Depends(db),
                       _principal: Principal = Depends(require_write)):
        exp = _get_experiment(session, experiment_id)
        if runner.is_running(exp.id):
            raise HTTPException(status_code=409, detail={
                "code": "conflict", "message": "experiment already running"})
        exp.status = "queued"
        session.commit()
        runner.start(request.app.state.session_factory, exp.id)
        return {"id": exp.id, "external_id": exp.external_id, "status": "queued"}

    @app.post("/api/v1/experiments/{experiment_id}/cancel", tags=["experiments"])
    def cancel_experiment(experiment_id: str, session=Depends(db),
                          _principal: Principal = Depends(require_write)):
        exp = _get_experiment(session, experiment_id)
        signalled = runner.cancel(exp.id)
        if not signalled and exp.status in ("pending", "queued"):
            exp.status = "cancelled"
            exp.finished_at = utcnow()
            session.commit()
            signalled = True
        return {"id": exp.id, "external_id": exp.external_id,
                "cancel_signalled": signalled, "status": exp.status}

    # ------------------------------------------------------------ benchmarks
    @app.get("/api/v1/benchmarks", tags=["benchmarks"])
    def list_benchmarks(session=Depends(db)):
        rows = session.scalars(select(Benchmark).order_by(Benchmark.name)).all()
        return {"items": [svc.benchmark_out(session, b) for b in rows],
                "total": len(rows)}

    @app.post("/api/v1/benchmarks/run", status_code=201, tags=["benchmarks"])
    def run_benchmark(payload: BenchmarkRunRequest, session=Depends(db),
                      _principal: Principal = Depends(require_write)):
        result = svc.run_benchmark(session, payload.name, payload.iterations)
        bench = session.get(Benchmark, result.benchmark_id)
        return {"benchmark": svc.benchmark_out(session, bench),
                "result": {"id": result.id, "status": result.status,
                           "metrics": result.metrics_json,
                           "duration_seconds": result.duration_seconds}}

    # ------------------------------------------------------------ evidence
    @app.get("/api/v1/evidence", tags=["evidence"])
    def list_evidence(session=Depends(db), limit: int = Query(100, ge=1, le=1000),
                      offset: int = Query(0, ge=0)):
        rows = session.scalars(select(EvidenceRecord)
                               .order_by(EvidenceRecord.id)
                               .limit(limit).offset(offset)).all()
        total = session.scalar(select(func.count(EvidenceRecord.id))) or 0
        return {"items": [svc.evidence_out(e) for e in rows], "total": total}

    @app.post("/api/v1/evidence/verify", tags=["evidence"])
    def verify_evidence(payload: EvidenceVerifyRequest | None = None,
                        _principal: Principal = Depends(require_write)):
        path: Path | None = None
        if payload and payload.path:
            try:
                path = svc.validate_repo_relative_path(payload.path)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail={
                    "code": "invalid_path", "message": str(exc)})
        return svc.verify_ledger_file(path)

    @app.get("/api/v1/evidence/{experiment_id}", tags=["evidence"])
    def evidence_for_experiment(experiment_id: str, session=Depends(db)):
        rows = session.scalars(select(EvidenceRecord).where(
            EvidenceRecord.experiment_external_id == experiment_id)).all()
        if not rows and experiment_id.isdigit():
            rows = session.scalars(select(EvidenceRecord).where(
                EvidenceRecord.experiment_id == int(experiment_id))).all()
        if not rows:
            raise _not_found(f"evidence for experiment {experiment_id}")
        return {"items": [svc.evidence_out(e) for e in rows], "total": len(rows)}

    # ------------------------------------------------------------ reports
    @app.get("/api/v1/reports", tags=["reports"])
    def list_reports(session=Depends(db), limit: int = Query(100, ge=1, le=1000),
                     offset: int = Query(0, ge=0)):
        rows = session.scalars(select(Report).order_by(Report.id.desc())
                               .limit(limit).offset(offset)).all()
        total = session.scalar(select(func.count(Report.id))) or 0
        return {"items": [svc.report_out(r) for r in rows], "total": total}

    @app.post("/api/v1/reports/generate", status_code=201, tags=["reports"])
    def generate_report(payload: ReportGenerateRequest, session=Depends(db),
                        _principal: Principal = Depends(require_write)):
        report = svc.generate_report(session, payload.title, payload.report_type)
        return svc.report_out(report, include_content=True)

    @app.get("/api/v1/reports/{report_id}", tags=["reports"])
    def get_report(report_id: str, session=Depends(db)):
        report = session.get(Report, int(report_id)) if report_id.isdigit() else None
        if report is None:
            raise _not_found(f"report {report_id}")
        return svc.report_out(report, include_content=True)

    # ------------------------------------------------- V3 claim intelligence
    # Additive only: the 20 V2 endpoints above are unchanged. Imports are
    # lazy so a broken optional dependency cannot stop the V2 API booting.
    def _repo_root() -> Path:
        return Path(__file__).resolve().parents[2]

    @app.get("/api/v1/claims-v3", tags=["claims-v3"])
    def list_claims_v3():
        """evidence/claims.json migrated to ClaimV3 (read-only)."""
        import json as _json

        from core.claim_intelligence.schema import migrate_v2_claims
        evidence = Path(os.environ.get(
            "NIRL_EVIDENCE_DIR", _repo_root() / "evidence"))
        try:
            v2 = _json.loads((evidence / "claims.json").read_text(
                encoding="utf-8"))
        except (OSError, ValueError):
            raise _not_found("claims.json")
        items = [c.to_dict() for c in migrate_v2_claims(
            v2 if isinstance(v2, list) else v2.get("claims", []))]
        return {"items": items, "total": len(items), "schema_version": "3.0"}

    @app.get("/api/v1/claim-graph", tags=["claims-v3"])
    def get_claim_graph():
        """Claim graph W1 (exported file if present, else built in memory)."""
        import json as _json

        evidence = Path(os.environ.get(
            "NIRL_EVIDENCE_DIR", _repo_root() / "evidence"))
        exported = evidence / "claim-graph-v3.json"
        if exported.exists():
            try:
                return _json.loads(exported.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        from core.claim_intelligence.graph import build_from_repo
        return build_from_repo(_repo_root())

    @app.get("/api/v1/mathematical/capabilities", tags=["claims-v3"])
    def mathematical_capabilities():
        """SymPy/mpmath/Lean availability; Lean absent means NOT_RUN."""
        from core.mathematical_engine.lean_backend import lean_capabilities
        from core.mathematical_engine.symbolic import capabilities
        return {"symbolic": capabilities(), "lean": lean_capabilities()}

    return app


app = create_app()
