"""Independent review: reviewers, COI, disputes, verdict separation (v3).

Policy carried over from docs/CONFLICT-OF-INTEREST.md:
- "None" is a valid COI declaration; silence (empty) is not.
- Author-run results cap at E3; a declared conflict also caps below E4.
  Only an independent, conflict-free reproduction may claim E4.
- Author-run and independent verdicts are always reported separately;
  an author verdict never silently becomes the consensus.
- Disputes are adjudicated by someone who is neither author nor reviewer
  of the disputed claim (maintainers recuse from their own claims).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EVIDENCE_ORDER = ("E0", "E1", "E2", "E3", "E4")
VERDICTS = ("CONFIRMED", "REJECTED", "INCONCLUSIVE", "NOT_RUN",
            "NOT_TESTABLE_YET", "INVALID_RUN")
RUN_TYPES = ("author", "independent")


class ReviewError(RuntimeError):
    pass


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cap_evidence_level(level: str, run_type: str, has_conflict: bool) -> str:
    """Apply the E4 gate: author-run or conflicted review caps at E3."""
    level = str(level or "E0").upper()
    if level not in EVIDENCE_ORDER:
        raise ReviewError(f"unknown evidence level {level!r}")
    if level == "E4" and (run_type != "independent" or has_conflict):
        return "E3"
    return level


@dataclass
class Reviewer:
    reviewer_id: str
    display_name: str = ""
    affiliation: str = ""
    coi_declaration: str = ""            # required; "none" is valid, "" is not
    authored_repositories: list[str] = field(default_factory=list)
    funding: list[str] = field(default_factory=list)
    holdings: list[str] = field(default_factory=list)
    relationships: list[str] = field(default_factory=list)
    registered_at: str = field(default_factory=_now_iso)

    def validate(self) -> list[str]:
        errors = []
        if not self.reviewer_id:
            errors.append("reviewer_id is required")
        if not (self.coi_declaration or "").strip():
            errors.append("coi_declaration is required ('none' is a valid "
                          "declaration; silence is not)")
        return errors

    def conflicts_for(self, repository: str | None = None,
                      claim_author: str | None = None) -> list[str]:
        conflicts = []
        if repository and repository in self.authored_repositories:
            conflicts.append(f"authored/contributed to {repository}")
        if claim_author and claim_author == self.reviewer_id:
            conflicts.append("is the claim author")
        if self.funding:
            conflicts.append(f"declared funding: {'; '.join(self.funding)}")
        if self.holdings:
            conflicts.append(f"declared holdings: {'; '.join(self.holdings)}")
        if self.relationships:
            conflicts.append(
                f"declared relationships: {'; '.join(self.relationships)}")
        return conflicts

    def is_independent_for(self, repository: str | None = None,
                           claim_author: str | None = None) -> bool:
        return not self.conflicts_for(repository, claim_author)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Reviewer":
        known = set(cls.__dataclass_fields__)  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class ReviewRecord:
    claim_id: str
    reviewer_id: str
    run_type: str                        # "author" | "independent"
    verdict: str
    evidence_level: str = "E0"
    repository: str | None = None
    claim_author: str | None = None
    conflicts: list[str] = field(default_factory=list)
    notes: str = ""
    reviewed_at: str = field(default_factory=_now_iso)

    def __post_init__(self) -> None:
        if self.run_type not in RUN_TYPES:
            raise ReviewError(f"run_type must be one of {RUN_TYPES}")
        if self.verdict not in VERDICTS:
            raise ReviewError(f"verdict must be one of {VERDICTS}")
        # The cap is applied at record time and stored, not just displayed.
        self.evidence_level = cap_evidence_level(
            self.evidence_level, self.run_type, bool(self.conflicts))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Dispute:
    dispute_id: str
    claim_id: str
    opened_by: str
    reason: str
    status: str = "OPEN"                 # OPEN | UPHELD | OVERTURNED | WITHDRAWN
    adjudicator: str | None = None
    resolution: str = ""
    opened_at: str = field(default_factory=_now_iso)
    resolved_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ReviewRegistry:
    """Reviewers + review records + disputes, with JSON persistence."""

    def __init__(self) -> None:
        self.reviewers: dict[str, Reviewer] = {}
        self.reviews: list[ReviewRecord] = []
        self.disputes: dict[str, Dispute] = {}

    # ------------------------------------------------------------ reviewers
    def register_reviewer(self, reviewer: Reviewer) -> Reviewer:
        errors = reviewer.validate()
        if errors:
            raise ReviewError("; ".join(errors))
        if reviewer.reviewer_id in self.reviewers:
            raise ReviewError(f"reviewer {reviewer.reviewer_id} already "
                              "registered; update COI via a new declaration, "
                              "do not silently replace it")
        self.reviewers[reviewer.reviewer_id] = reviewer
        return reviewer

    # --------------------------------------------------------------- reviews
    def submit_review(self, claim_id: str, reviewer_id: str, verdict: str,
                      evidence_level: str = "E0",
                      repository: str | None = None,
                      claim_author: str | None = None,
                      notes: str = "") -> ReviewRecord:
        reviewer = self.reviewers.get(reviewer_id)
        if reviewer is None:
            raise ReviewError(f"reviewer {reviewer_id} is not registered "
                              "(no COI declaration on file)")
        conflicts = reviewer.conflicts_for(repository, claim_author)
        # Run type is derived, not self-declared: authoring the repo/claim
        # makes it an author run even if the reviewer claims independence.
        is_author = bool(repository and repository in reviewer.authored_repositories) \
            or (claim_author is not None and claim_author == reviewer_id)
        record = ReviewRecord(
            claim_id=claim_id, reviewer_id=reviewer_id,
            run_type="author" if is_author else "independent",
            verdict=verdict, evidence_level=evidence_level,
            repository=repository, claim_author=claim_author,
            conflicts=conflicts, notes=notes)
        self.reviews.append(record)
        return record

    def verdict_summary(self, claim_id: str) -> dict[str, Any]:
        """Author-run vs independent verdicts, kept separate."""
        mine = [r for r in self.reviews if r.claim_id == claim_id]
        author = [r for r in mine if r.run_type == "author"]
        independent = [r for r in mine if r.run_type == "independent"]
        open_disputes = [d.dispute_id for d in self.disputes.values()
                         if d.claim_id == claim_id and d.status == "OPEN"]
        consensus = None
        if independent:
            verdicts = {r.verdict for r in independent}
            consensus = verdicts.pop() if len(verdicts) == 1 else "DISPUTED"
        return {
            "claim_id": claim_id,
            "author_verdicts": [r.to_dict() for r in author],
            "independent_verdicts": [r.to_dict() for r in independent],
            "independent_consensus": consensus,   # None = never independently run
            "max_independent_evidence": max(
                (r.evidence_level for r in independent),
                key=EVIDENCE_ORDER.index, default=None),
            "open_disputes": open_disputes,
            "status": "NOT_RUN" if not independent else
                      ("DISPUTED" if open_disputes or consensus == "DISPUTED"
                       else "INDEPENDENTLY_REVIEWED"),
        }

    # -------------------------------------------------------------- disputes
    def open_dispute(self, dispute_id: str, claim_id: str, opened_by: str,
                     reason: str) -> Dispute:
        if dispute_id in self.disputes:
            raise ReviewError(f"dispute {dispute_id} already exists")
        if not reason.strip():
            raise ReviewError("dispute requires a reason")
        dispute = Dispute(dispute_id=dispute_id, claim_id=claim_id,
                          opened_by=opened_by, reason=reason)
        self.disputes[dispute_id] = dispute
        return dispute

    def adjudicate(self, dispute_id: str, adjudicator: str, outcome: str,
                   resolution: str, claim_author: str | None = None) -> Dispute:
        dispute = self.disputes.get(dispute_id)
        if dispute is None:
            raise ReviewError(f"unknown dispute {dispute_id}")
        if dispute.status != "OPEN":
            raise ReviewError(f"dispute {dispute_id} already {dispute.status}")
        if outcome not in ("UPHELD", "OVERTURNED", "WITHDRAWN"):
            raise ReviewError("outcome must be UPHELD/OVERTURNED/WITHDRAWN")
        parties = {dispute.opened_by, claim_author} | {
            r.reviewer_id for r in self.reviews if r.claim_id == dispute.claim_id}
        if adjudicator in parties:
            raise ReviewError(
                f"{adjudicator} is a party to claim {dispute.claim_id} and "
                "must recuse; adjudication needs an uninvolved reviewer")
        if adjudicator not in self.reviewers:
            raise ReviewError(f"adjudicator {adjudicator} is not registered "
                              "(no COI declaration on file)")
        dispute.status = outcome
        dispute.adjudicator = adjudicator
        dispute.resolution = resolution
        dispute.resolved_at = _now_iso()
        return dispute

    # ----------------------------------------------------------- persistence
    def to_dict(self) -> dict[str, Any]:
        return {"reviewers": [r.to_dict() for r in self.reviewers.values()],
                "reviews": [r.to_dict() for r in self.reviews],
                "disputes": [d.to_dict() for d in self.disputes.values()]}

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2,
                                   ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: str | Path) -> "ReviewRegistry":
        reg = cls()
        path = Path(path)
        if not path.exists():
            return reg
        data = json.loads(path.read_text(encoding="utf-8"))
        for r in data.get("reviewers", []):
            reviewer = Reviewer.from_dict(r)
            reg.reviewers[reviewer.reviewer_id] = reviewer
        known = set(ReviewRecord.__dataclass_fields__)  # type: ignore[attr-defined]
        reg.reviews = [ReviewRecord(**{k: v for k, v in r.items() if k in known})
                       for r in data.get("reviews", [])]
        known_d = set(Dispute.__dataclass_fields__)  # type: ignore[attr-defined]
        for d in data.get("disputes", []):
            dispute = Dispute(**{k: v for k, v in d.items() if k in known_d})
            reg.disputes[dispute.dispute_id] = dispute
        return reg
