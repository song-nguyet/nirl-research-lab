"""Cross-lab review (NIRL v3.1): five review layers, enforced in code.

Layers: Automated -> Internal -> Cross-Lab -> External Expert ->
Independent Reproduction. Hard rules enforced here (not just documented):
- A reviewer declaration must carry identity, expertise, affiliations,
  financial interests, conflicts, scope and methodology.
- Nobody may certify their own work at E4; E4 requires the Independent
  Reproduction layer, a complete declaration, a COI declaration on file,
  and no detected conflict.
- Evidence level cannot exceed what the review layer supports.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum

from nirl.conflict_registry import ConflictRegistry


class ReviewLayer(str, Enum):
    AUTOMATED = "automated"
    INTERNAL = "internal"
    CROSS_LAB = "cross_lab"
    EXTERNAL_EXPERT = "external_expert"
    INDEPENDENT_REPRODUCTION = "independent_reproduction"


# Highest evidence level each layer can support.
LAYER_MAX_EVIDENCE = {
    ReviewLayer.AUTOMATED: "E1",
    ReviewLayer.INTERNAL: "E2",
    ReviewLayer.CROSS_LAB: "E3",
    ReviewLayer.EXTERNAL_EXPERT: "E3",
    ReviewLayer.INDEPENDENT_REPRODUCTION: "E4",
}
_LEVELS = ["E0", "E1", "E2", "E3", "E4"]

DECLARATION_FIELDS = ["identity", "expertise", "affiliations",
                      "financial_interests", "conflicts", "scope", "methodology"]


@dataclass
class ReviewerDeclaration:
    identity: str = ""
    expertise: str = ""
    affiliations: list[str] = field(default_factory=list)
    financial_interests: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    scope: str = ""
    methodology: str = ""

    def missing_fields(self) -> list[str]:
        missing = []
        for f in DECLARATION_FIELDS:
            v = getattr(self, f)
            if v is None or (isinstance(v, str) and not v.strip()):
                missing.append(f)
            # list fields may legitimately be empty (= "none"), but the
            # declaration object must exist; emptiness is an explicit "none".
        return missing

    def is_complete(self) -> bool:
        return not self.missing_fields()


@dataclass
class Review:
    claim_id: str
    layer: ReviewLayer
    reviewer_id: str
    author_ids: list[str]
    verdict: str  # CONFIRMED | REJECTED | INCONCLUSIVE
    evidence_level_requested: str
    declaration: ReviewerDeclaration
    statement: str = ""
    author_affiliations: list[str] = field(default_factory=list)


class ReviewRejected(PermissionError):
    pass


class CrossLabReviewer:
    def __init__(self, conflict_registry: ConflictRegistry | None = None):
        self.registry = conflict_registry or ConflictRegistry()
        self.reviews: list[dict] = []

    def submit(self, review: Review) -> dict:
        if review.verdict not in ("CONFIRMED", "REJECTED", "INCONCLUSIVE"):
            raise ReviewRejected(f"invalid verdict {review.verdict}")
        if review.evidence_level_requested not in _LEVELS:
            raise ReviewRejected(f"invalid evidence level {review.evidence_level_requested}")
        missing = review.declaration.missing_fields()
        if missing:
            raise ReviewRejected(f"reviewer declaration incomplete, missing: {missing}")
        if review.declaration.identity != review.reviewer_id:
            raise ReviewRejected("declaration identity must match reviewer_id")
        cap = LAYER_MAX_EVIDENCE[review.layer]
        if _LEVELS.index(review.evidence_level_requested) > _LEVELS.index(cap):
            raise ReviewRejected(
                f"layer {review.layer.value} supports at most {cap}, "
                f"not {review.evidence_level_requested}")
        conflict = self.registry.check(review.reviewer_id, review.author_ids,
                                       review.author_affiliations)
        is_self = review.reviewer_id in review.author_ids
        if review.evidence_level_requested == "E4":
            if is_self:
                raise ReviewRejected("self-certification at E4 is forbidden")
            if review.layer is not ReviewLayer.INDEPENDENT_REPRODUCTION:
                raise ReviewRejected("E4 requires independent reproduction layer")
            if not conflict["declaration_on_file"]:
                raise ReviewRejected("E4 requires a COI declaration on file")
            if conflict["conflict"]:
                raise ReviewRejected(f"E4 blocked by conflict: {conflict['reasons']}")
        elif conflict["conflict"] and review.layer in (
                ReviewLayer.CROSS_LAB, ReviewLayer.EXTERNAL_EXPERT):
            raise ReviewRejected(f"conflicted reviewer at {review.layer.value}: "
                                 f"{conflict['reasons']}")
        record = {**asdict(review), "layer": review.layer.value,
                  "conflict_check": conflict, "self_review": is_self,
                  "evidence_level_granted": review.evidence_level_requested}
        self.reviews.append(record)
        return record

    def public_statements(self) -> list[dict]:
        return [{"claim_id": r["claim_id"], "layer": r["layer"],
                 "reviewer_id": r["reviewer_id"], "verdict": r["verdict"],
                 "evidence_level_granted": r["evidence_level_granted"],
                 "statement": r["statement"],
                 "affiliations": r["declaration"]["affiliations"],
                 "financial_interests": r["declaration"]["financial_interests"]}
                for r in self.reviews]
