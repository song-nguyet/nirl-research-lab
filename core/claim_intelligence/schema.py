"""ClaimV3 schema (NIRL v3, spec 4.1) + V2 -> V3 migration.

Honesty rules:
- Fields V2 never recorded stay ``None`` and are listed in ``missing_fields``;
  migration never invents an author, metric, hash or falsification condition.
- ``status`` is the run status (PASS/FAIL/...); ``verdict`` keeps the V2
  CONFIRMED/REJECTED wording so old consumers keep working.
- A claim with no operational definition / verification method cannot be
  tested as stated -> status NOT_TESTABLE_YET (its legacy verdict, if any,
  is preserved in ``legacy`` but not promoted to a V3 verdict).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class ClaimStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"
    NOT_RUN = "NOT_RUN"
    NOT_TESTABLE_YET = "NOT_TESTABLE_YET"
    INVALID_RUN = "INVALID_RUN"


class Verdict(str, Enum):
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    INCONCLUSIVE = "INCONCLUSIVE"
    NOT_RUN = "NOT_RUN"
    NOT_TESTABLE_YET = "NOT_TESTABLE_YET"
    INVALID_RUN = "INVALID_RUN"


EVIDENCE_LEVELS = ("E0", "E1", "E2", "E3", "E4")
SCHEMA_VERSION = "3.0"

# Spec 4.1 fields, in order.
SPEC_FIELDS = (
    "claim_id", "repository", "repository_commit", "source_file",
    "source_line", "original_claim", "author", "hypothesis", "assumptions",
    "operational_definition", "scope", "primary_metric", "secondary_metrics",
    "baseline", "negative_control", "ablation_plan", "falsification_condition",
    "protocol_id", "dataset_hash", "model_hash", "random_seed_plan",
    "statistical_plan", "compute_budget", "evidence_level", "status",
    "reviewer", "limitations",
)

_CLAIM_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_HASH_RE = re.compile(r"^[0-9a-fA-F]{32,128}$")


@dataclass
class ClaimV3:
    claim_id: str
    repository: str
    repository_commit: str | None = None
    source_file: str | None = None
    source_line: int | None = None
    original_claim: str | None = None
    author: str | None = None
    hypothesis: str | None = None
    assumptions: list[str] = field(default_factory=list)
    operational_definition: str | None = None
    scope: str | None = None
    primary_metric: str | None = None
    secondary_metrics: list[str] = field(default_factory=list)
    baseline: str | None = None
    negative_control: str | None = None
    ablation_plan: Any = None            # str or list[str]
    falsification_condition: str | None = None
    protocol_id: str | None = None
    dataset_hash: str | None = None
    model_hash: str | None = None
    random_seed_plan: Any = None         # dict/list/str describing seed schedule
    statistical_plan: Any = None         # dict/str
    compute_budget: dict[str, Any] | None = None
    evidence_level: str = "E0"
    status: str = ClaimStatus.NOT_RUN.value
    reviewer: str | None = None
    limitations: str | None = None
    # --- V3 bookkeeping beyond spec 4.1 (kept explicit, never hidden) ---
    verdict: str = Verdict.NOT_RUN.value
    schema_version: str = SCHEMA_VERSION
    missing_fields: list[str] = field(default_factory=list)
    legacy: dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------ util
    def compute_missing(self) -> list[str]:
        """Spec fields that are None / empty list right now."""
        out = []
        for name in SPEC_FIELDS:
            v = getattr(self, name)
            if v is None or (isinstance(v, (list, dict)) and not v):
                out.append(name)
        return out

    def is_operationalizable(self) -> bool:
        """Testable as stated: a claim text plus a way to measure it."""
        return bool(self.original_claim) and bool(
            self.operational_definition or self.primary_metric)

    def validate(self, raise_on_error: bool = False) -> list[str]:
        errors: list[str] = []
        if not self.claim_id or not _CLAIM_ID_RE.match(str(self.claim_id)):
            errors.append(f"claim_id invalid: {self.claim_id!r}")
        if not self.repository:
            errors.append("repository is required")
        if self.repository_commit is not None and not _COMMIT_RE.match(
                str(self.repository_commit)):
            errors.append("repository_commit must be a 7-40 char hex SHA")
        if self.source_line is not None and (
                not isinstance(self.source_line, int)
                or isinstance(self.source_line, bool) or self.source_line < 1):
            errors.append("source_line must be a positive int or None")
        if self.source_line is not None and not self.source_file:
            errors.append("source_line without source_file is not traceable")
        for name in ("assumptions", "secondary_metrics"):
            if not isinstance(getattr(self, name), list):
                errors.append(f"{name} must be a list")
        for name in ("dataset_hash", "model_hash"):
            v = getattr(self, name)
            if v is not None and not _HASH_RE.match(str(v)):
                errors.append(f"{name} must be a hex hash or None (got {v!r})")
        if self.compute_budget is not None and not isinstance(
                self.compute_budget, dict):
            errors.append("compute_budget must be a dict or None")
        if self.evidence_level not in EVIDENCE_LEVELS:
            errors.append(f"evidence_level must be one of {EVIDENCE_LEVELS}")
        if self.status not in {s.value for s in ClaimStatus}:
            errors.append(f"status must be one of {[s.value for s in ClaimStatus]}")
        if self.verdict not in {v.value for v in Verdict}:
            errors.append(f"verdict must be one of {[v.value for v in Verdict]}")
        # status/verdict coherence (V2 compatibility mapping)
        coherent = {
            ClaimStatus.PASS.value: {Verdict.CONFIRMED.value},
            ClaimStatus.FAIL.value: {Verdict.REJECTED.value},
            ClaimStatus.INCONCLUSIVE.value: {Verdict.INCONCLUSIVE.value},
            ClaimStatus.NOT_RUN.value: {Verdict.NOT_RUN.value},
            ClaimStatus.NOT_TESTABLE_YET.value: {
                Verdict.NOT_TESTABLE_YET.value, Verdict.NOT_RUN.value},
            ClaimStatus.INVALID_RUN.value: {Verdict.INVALID_RUN.value},
        }
        if self.status in coherent and self.verdict not in coherent[self.status]:
            errors.append(
                f"status {self.status} is incoherent with verdict {self.verdict}")
        if self.status in (ClaimStatus.PASS.value, ClaimStatus.FAIL.value) \
                and not self.is_operationalizable():
            errors.append("PASS/FAIL requires an operationalizable claim "
                          "(original_claim + operational_definition/primary_metric)")
        if raise_on_error and errors:
            raise ValueError("; ".join(errors))
        return errors

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["missing_fields"] = self.compute_missing()
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ClaimV3":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


_V2_STATUS_MAP = {
    "CONFIRMED": (ClaimStatus.PASS.value, Verdict.CONFIRMED.value),
    "REJECTED": (ClaimStatus.FAIL.value, Verdict.REJECTED.value),
    "INCONCLUSIVE": (ClaimStatus.INCONCLUSIVE.value, Verdict.INCONCLUSIVE.value),
    "NOT_RUN": (ClaimStatus.NOT_RUN.value, Verdict.NOT_RUN.value),
    "PASS": (ClaimStatus.PASS.value, Verdict.CONFIRMED.value),
    "FAIL": (ClaimStatus.FAIL.value, Verdict.REJECTED.value),
}


def migrate_v2_claim(v2: dict[str, Any]) -> ClaimV3:
    """Convert one evidence/claims.json (V2) record to ClaimV3.

    Only values actually present in V2 are carried over. In particular the
    V2 ``reviewer`` is NOT copied into ``author``, the dataset *name* is not
    a ``dataset_hash``, and no primary metric / falsification condition is
    synthesised from the claim title.
    """
    status, verdict = _V2_STATUS_MAP.get(
        str(v2.get("status") or v2.get("verdict") or "NOT_RUN").upper(),
        (ClaimStatus.NOT_RUN.value, Verdict.NOT_RUN.value))
    baselines = v2.get("baselines") or []
    baseline = v2.get("baseline") or ("; ".join(baselines) if baselines else None)
    claim = ClaimV3(
        claim_id=str(v2.get("claim_id", "")),
        repository=str(v2.get("repository", "")),
        repository_commit=v2.get("commit_sha") or v2.get("commit"),
        source_file=v2.get("source_file"),
        source_line=v2.get("source_line"),
        original_claim=v2.get("claim_title") or v2.get("claim_description")
        or v2.get("description"),
        author=v2.get("author"),  # absent in V2 -> None, listed as missing
        hypothesis=v2.get("hypothesis"),
        assumptions=list(v2.get("assumptions") or []),
        operational_definition=v2.get("verification_method")
        or v2.get("methodology"),
        scope=v2.get("scope"),
        primary_metric=v2.get("primary_metric"),
        secondary_metrics=list(v2.get("secondary_metrics") or []),
        baseline=baseline,
        negative_control=v2.get("negative_control"),
        ablation_plan=v2.get("ablation_plan"),
        falsification_condition=v2.get("falsification_condition"),
        protocol_id=v2.get("benchmark_id") or v2.get("protocol_id"),
        dataset_hash=v2.get("dataset_hash"),
        model_hash=v2.get("model_hash"),
        random_seed_plan=v2.get("random_seed_plan"),
        statistical_plan=v2.get("statistical_plan"),
        compute_budget=v2.get("compute_budget"),
        evidence_level=v2.get("evidence_level") or "E0",
        status=status,
        reviewer=v2.get("reviewer"),
        limitations=v2.get("limitations"),
        verdict=verdict,
        legacy={k: v2[k] for k in (
            "claim_category", "claim_description", "original_evidence",
            "dataset", "result", "results", "confidence", "status", "verdict",
            "benchmark_id", "baselines") if k in v2},
    )
    if not claim.is_operationalizable():
        # Cannot be tested as stated: do not carry a PASS/FAIL verdict over.
        claim.status = ClaimStatus.NOT_TESTABLE_YET.value
        claim.verdict = Verdict.NOT_TESTABLE_YET.value
    claim.missing_fields = claim.compute_missing()
    return claim


def migrate_v2_claims(v2_claims: list[dict[str, Any]]) -> list[ClaimV3]:
    return [migrate_v2_claim(c) for c in v2_claims]
