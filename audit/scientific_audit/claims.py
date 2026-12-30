"""Scientific claim registry (spec 5.4). Every claim carries methodology, baselines,
dataset, results, limitations and a verdict: CONFIRMED / REJECTED / INCONCLUSIVE."""
import json
from pathlib import Path
from pydantic import BaseModel, Field

class Claim(BaseModel):
    claim_id: str
    description: str
    repository: str
    commit: str | None = None
    methodology: str = ""
    baselines: list[str] = Field(default_factory=list)
    dataset: str = ""
    results: str = ""
    limitations: str = ""
    verdict: str = "INCONCLUSIVE"  # CONFIRMED | REJECTED | INCONCLUSIVE
    evidence_level: str = "E0"

class ClaimRegistry:
    def __init__(self, path):
        self.path = Path(path)
        self.claims = {}
        if self.path.exists():
            for c in json.loads(self.path.read_text()):
                claim = Claim(**c)
                self.claims[claim.claim_id] = claim
    def add(self, claim: Claim):
        if claim.verdict not in ("CONFIRMED","REJECTED","INCONCLUSIVE"):
            raise ValueError("verdict must be CONFIRMED/REJECTED/INCONCLUSIVE")
        self.claims[claim.claim_id] = claim
        return claim
    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([c.model_dump() for c in self.claims.values()],
                                        indent=2, ensure_ascii=False))
    def by_repo(self, repo):
        return [c for c in self.claims.values() if c.repository == repo]
