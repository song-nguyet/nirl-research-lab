"""Scientific claim registry (NIRL V2, spec 5.4).

Every claim carries the full V2 field set: claim_id, repository, commit_sha,
claim_title, claim_description, claim_category, original_evidence,
verification_method, benchmark_id, baseline, dataset, result, confidence,
limitations, status (CONFIRMED/REJECTED/INCONCLUSIVE/NOT_RUN), reviewer.
Legacy V1 field names (description, commit, methodology, baselines, results,
verdict) are accepted on input and exposed as read-only aliases so old code
and old claims.json files keep working; saving always writes V2 fields
(plus legacy mirrors for downstream consumers).
"""
import json
from pathlib import Path

from pydantic import BaseModel, model_validator

STATUSES = ("CONFIRMED", "REJECTED", "INCONCLUSIVE", "NOT_RUN")
V2_FIELDS = ["claim_id", "repository", "commit_sha", "claim_title",
             "claim_description", "claim_category", "original_evidence",
             "verification_method", "benchmark_id", "baseline", "dataset",
             "result", "confidence", "limitations", "status", "reviewer"]


class Claim(BaseModel):
    claim_id: str
    repository: str
    commit_sha: str | None = None
    claim_title: str = ""
    claim_description: str = ""
    claim_category: str = "unspecified"
    original_evidence: str = ""
    verification_method: str = ""
    benchmark_id: str | None = None
    baseline: str = ""
    dataset: str = ""
    result: str = ""
    confidence: float | None = None
    limitations: str = ""
    status: str = "INCONCLUSIVE"
    reviewer: str = "nirl-lab"
    evidence_level: str = "E0"

    @model_validator(mode="before")
    @classmethod
    def _migrate_v1(cls, data):
        if not isinstance(data, dict):
            return data
        d = dict(data)
        d.setdefault("claim_description", d.pop("description", "") or "")
        if not d.get("claim_title"):
            d["claim_title"] = (d["claim_description"][:80]
                                if d.get("claim_description") else d.get("claim_id", ""))
        d.setdefault("commit_sha", d.pop("commit", None))
        d.setdefault("verification_method", d.pop("methodology", "") or "")
        baselines = d.pop("baselines", None)
        if baselines and not d.get("baseline"):
            d["baseline"] = "; ".join(baselines) if isinstance(baselines, list) else str(baselines)
        d.setdefault("result", d.pop("results", "") or "")
        d.setdefault("status", d.pop("verdict", "INCONCLUSIVE") or "INCONCLUSIVE")
        if d.get("confidence") is None and d.get("status") in ("CONFIRMED", "REJECTED"):
            d["confidence"] = 0.8 if d.get("evidence_level") in ("E1", "E2") else 0.5
        return d

    @property
    def description(self):
        return self.claim_description

    @property
    def verdict(self):
        # legacy 3-valued verdict; V2 status may also be NOT_RUN
        return self.status if self.status in (
            "CONFIRMED", "REJECTED", "INCONCLUSIVE") else "INCONCLUSIVE"

    @property
    def commit(self):
        return self.commit_sha

    @property
    def methodology(self):
        return self.verification_method

    @property
    def results(self):
        return self.result

    def to_v2_dict(self):
        d = {f: getattr(self, f) for f in V2_FIELDS}
        d["evidence_level"] = self.evidence_level
        d.update({"description": self.claim_description, "verdict": self.verdict,
                  "commit": self.commit_sha, "methodology": self.verification_method,
                  "results": self.result,
                  "baselines": [self.baseline] if self.baseline else []})
        return d


class ClaimRegistry:
    def __init__(self, path):
        self.path = Path(path)
        self.claims = {}
        if self.path.exists():
            for c in json.loads(self.path.read_text()):
                claim = Claim(**c)
                self.claims[claim.claim_id] = claim

    def add(self, claim: Claim):
        if claim.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        self.claims[claim.claim_id] = claim
        return claim

    def upsert(self, claim: Claim):
        return self.add(claim)

    def get(self, claim_id):
        return self.claims.get(claim_id)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(
            [c.to_v2_dict() for c in self.claims.values()],
            indent=2, ensure_ascii=False))

    def by_repo(self, repo):
        return [c for c in self.claims.values() if c.repository == repo]

    def validate_all(self):
        from core.evidence_engine.schema import validate_claim
        return {cid: validate_claim(c.to_v2_dict())
                for cid, c in self.claims.items()}
