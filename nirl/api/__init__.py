"""NIRL v3.1 API groups (spec section 17) as a new FastAPI router.

Mounted alongside — never replacing — the v3.0 backend (backend/api/main.py).
Groups: /api/v1/targets, claims, experiments, benchmarks, models, datasets,
hardware, evidence, reviews, reproductions, reports. Note: v3.0 already
serves some /api/v1/claims|experiments|benchmarks|evidence|reports routes;
mount this router in a fresh app (create_app) or under a prefix to avoid
shadowing — see docs/V31-IMPLEMENTATION-REPORT.md.

Auth: bearer token (constant-time compare) required for writes, and for
reads when a token is configured. Rate limiting: in-memory sliding window.
Validation: pydantic. Audit: every request recorded (in-memory + optional
AuditLog). Data: real claims/ledger, read-only; derived groups say so.
"""
from __future__ import annotations

import hmac
import os
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

from nirl.cross_lab_reviewer import (CrossLabReviewer, Review, ReviewLayer,
                                     ReviewRejected, ReviewerDeclaration)
from nirl.evidence_engine import load_claims, load_ledger, verify_chain
from nirl.evidence_portal import EvidencePortal, sanitize
from nirl.reporting_engine import build_report
from nirl.reproduction_manager import validate_result_submission

GROUPS = ["targets", "claims", "experiments", "benchmarks", "models",
          "datasets", "hardware", "evidence", "reviews", "reproductions",
          "reports"]


class ReviewIn(BaseModel):
    claim_id: str = Field(min_length=1, max_length=200)
    layer: ReviewLayer
    reviewer_id: str = Field(min_length=1, max_length=200)
    author_ids: list[str] = Field(default_factory=list)
    verdict: str = Field(pattern="^(CONFIRMED|REJECTED|INCONCLUSIVE)$")
    evidence_level_requested: str = Field(pattern="^E[0-4]$")
    declaration: dict
    statement: str = ""


class ReproductionIn(BaseModel):
    claim_id: str = Field(min_length=1, max_length=200)
    reviewer_id: str = Field(min_length=1, max_length=200)
    verdict: str = Field(pattern="^(CONFIRMED|REJECTED|INCONCLUSIVE)$")
    environment: dict = Field(default_factory=dict)
    raw_result: dict = Field(default_factory=dict)
    declaration: dict = Field(default_factory=dict)
    limitations: str = ""


class RateLimiter:
    def __init__(self, limit: int = 120, window_s: float = 60.0):
        self.limit, self.window_s = limit, window_s
        self._hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> bool:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window_s:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True


def create_router(root=None, api_token: str | None = None,
                  rate_limit: int = 120, audit_log=None,
                  reviewer: CrossLabReviewer | None = None) -> APIRouter:
    token = api_token if api_token is not None else os.environ.get("NIRL_API_TOKEN")
    claims, ledger = load_claims(root), load_ledger(root)
    portal = EvidencePortal(claims=claims, ledger=ledger)
    reviewer = reviewer or CrossLabReviewer()
    limiter = RateLimiter(limit=rate_limit)
    audit_trail: list[dict] = []
    router = APIRouter(prefix="/api/v1", tags=["nirl-v31"])
    router.audit_trail = audit_trail  # exposed for tests/inspection
    router.reviewer = reviewer

    def guard(request: Request):
        if not limiter.check(request.client.host if request.client else "?"):
            raise HTTPException(429, "rate limit exceeded")
        audit_trail.append({"method": request.method, "path": request.url.path,
                            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        if audit_log:
            audit_log.append("api", f"{request.method} {request.url.path}", {})
        if token:
            auth = request.headers.get("authorization", "")
            supplied = auth[7:] if auth.lower().startswith("bearer ") else ""
            if not hmac.compare_digest(supplied, token):
                raise HTTPException(401, "valid bearer token required")

    def write_guard(request: Request):
        guard(request)
        if not token:
            raise HTTPException(403, "writes disabled: no API token configured "
                                     "(fail-closed)")

    # ---------------------------------------------------------- read groups
    @router.get("/targets", dependencies=[Depends(guard)])
    def targets():
        return {"targets": portal.projects(), "source": "derived from claims.json"}

    @router.get("/claims", dependencies=[Depends(guard)])
    def list_claims(limit: int = Query(100, ge=1, le=1000),
                    status: str | None = None):
        rows = [c for c in claims if not status or c.get("status") == status]
        return {"claims": sanitize(rows[:limit]), "total": len(rows)}

    @router.get("/claims/{claim_id}", dependencies=[Depends(guard)])
    def get_claim(claim_id: str):
        for c in claims:
            if c["claim_id"] == claim_id:
                return sanitize(c)
        raise HTTPException(404, f"claim not found: {claim_id}")

    @router.get("/experiments", dependencies=[Depends(guard)])
    def experiments(limit: int = Query(100, ge=1, le=1000)):
        rows = portal.experiment_history()
        return {"experiments": rows[:limit], "total": len(rows)}

    @router.get("/benchmarks", dependencies=[Depends(guard)])
    def benchmarks():
        return {"benchmarks": portal.benchmarks()}

    @router.get("/models", dependencies=[Depends(guard)])
    def models():
        seen = sorted({r.get("model_hash") for r in ledger if r.get("model_hash")})
        return {"models": [{"model_hash": h} for h in seen],
                "note": "only model hashes recorded in ledger; empty = none recorded"}

    @router.get("/datasets", dependencies=[Depends(guard)])
    def datasets():
        seen = sorted({c.get("dataset") for c in claims if c.get("dataset")})
        return {"datasets": [{"dataset": d} for d in seen]}

    @router.get("/hardware", dependencies=[Depends(guard)])
    def hardware():
        seen = sorted({str(r.get("hardware")) for r in ledger if r.get("hardware")})
        return {"hardware": [{"hardware": h} for h in seen]}

    @router.get("/evidence", dependencies=[Depends(guard)])
    def evidence():
        return portal.ledger_view()

    @router.get("/evidence/verify", dependencies=[Depends(guard)])
    def evidence_verify():
        return verify_chain(ledger)

    @router.get("/reviews", dependencies=[Depends(guard)])
    def reviews():
        return {"reviews": reviewer.public_statements()}

    @router.get("/reproductions", dependencies=[Depends(guard)])
    def reproductions():
        return {"reproductions": portal.section_data("reproductions"),
                "note": "no independent reproduction recorded yet" if not
                        portal.reproductions else ""}

    @router.get("/reports", dependencies=[Depends(guard)])
    def reports():
        return build_report(claims=claims, ledger=ledger)

    # --------------------------------------------------------- write groups
    @router.post("/reviews", status_code=201, dependencies=[Depends(write_guard)])
    def submit_review(payload: ReviewIn):
        review = Review(claim_id=payload.claim_id, layer=payload.layer,
                        reviewer_id=payload.reviewer_id,
                        author_ids=payload.author_ids, verdict=payload.verdict,
                        evidence_level_requested=payload.evidence_level_requested,
                        declaration=ReviewerDeclaration(**{
                            k: payload.declaration.get(k, "" if k in
                                ("identity", "expertise", "scope", "methodology")
                                else [])
                            for k in ("identity", "expertise", "affiliations",
                                      "financial_interests", "conflicts",
                                      "scope", "methodology")}),
                        statement=payload.statement)
        try:
            return sanitize(reviewer.submit(review))
        except ReviewRejected as exc:
            raise HTTPException(403, str(exc))

    @router.post("/reproductions", status_code=201,
                 dependencies=[Depends(write_guard)])
    def submit_reproduction(payload: ReproductionIn):
        result = validate_result_submission(payload.model_dump())
        if not result["valid"]:
            raise HTTPException(422, {"errors": result["errors"]})
        portal.reproductions.append(sanitize(payload.model_dump()))
        return {"accepted": True, "claim_id": payload.claim_id,
                "note": "recorded as submission; E4 still requires cross-lab "
                        "review enforcement, not this endpoint alone"}

    return router


def create_app(root=None, api_token: str | None = None, **kwargs) -> FastAPI:
    app = FastAPI(title="NIRL v3.1 API (section 17 groups)",
                  version="3.1.0-draft")
    app.include_router(create_router(root=root, api_token=api_token, **kwargs))

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "groups": GROUPS}

    return app
