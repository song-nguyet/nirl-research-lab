"""Preregistration + enforcement (NIRL v3).

Rule: an E2/E3 (and, by the same logic, E4) experiment may only run against
a preregistration that (a) is complete, (b) hashes to its recorded content
hash, and (c) was registered *before* the experiment started. Anything else
is blocked: ``enforce_experiment`` raises ``PreregistrationError`` by default,
or returns an INVALID_RUN verdict dict with ``mode="invalid_run"``.
E0/E1 exploratory work is allowed without one but is labelled as such.

A protocol may be amended, but never silently: every amendment appends a
change-log entry (reason required once results exist), bumps the version and
recomputes the hash while keeping ``original_hash`` for audit.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "claim_id", "hypothesis", "primary_endpoint", "baselines",
    "dataset_splits", "seed_schedule", "stopping_rules", "statistical_plan",
    "compute_budget", "falsification_condition",
)
ENFORCED_LEVELS = ("E2", "E3", "E4")


class PreregistrationError(RuntimeError):
    """Raised when an experiment is blocked by preregistration enforcement."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_ts(ts: str | datetime) -> datetime:
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    text = str(ts).strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@dataclass
class Preregistration:
    claim_id: str
    hypothesis: str
    primary_endpoint: str
    baselines: list[str] = field(default_factory=list)
    secondary_endpoints: list[str] = field(default_factory=list)
    dataset_splits: dict[str, Any] = field(default_factory=dict)
    exclusion_criteria: list[str] = field(default_factory=list)
    seed_schedule: list[int] = field(default_factory=list)
    stopping_rules: str = ""
    statistical_plan: Any = None          # dict or str
    compute_budget: dict[str, Any] = field(default_factory=dict)
    falsification_condition: str = ""
    negative_control: str | None = None
    ablation_plan: Any = None
    registered_at: str = field(default_factory=_now_iso)
    registered_by: str | None = None
    version: int = 1
    content_hash: str = ""
    original_hash: str = ""
    change_log: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.content_hash:
            self.content_hash = self.compute_hash()
        if not self.original_hash:
            self.original_hash = self.content_hash

    def _hashable(self) -> dict[str, Any]:
        d = asdict(self)
        for k in ("content_hash", "original_hash", "change_log"):
            d.pop(k, None)
        return d

    def compute_hash(self) -> str:
        canonical = json.dumps(self._hashable(), sort_keys=True,
                               ensure_ascii=False, default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def verify_hash(self) -> bool:
        return bool(self.content_hash) and self.content_hash == self.compute_hash()

    def validate(self) -> list[str]:
        errors = []
        for name in REQUIRED_FIELDS:
            v = getattr(self, name)
            if v is None or (isinstance(v, (str, list, dict)) and not v):
                errors.append(f"preregistration missing required field: {name}")
        try:
            _parse_ts(self.registered_at)
        except (ValueError, TypeError):
            errors.append(f"registered_at not ISO-8601: {self.registered_at!r}")
        if not self.verify_hash():
            errors.append("content_hash does not match preregistration content "
                          "(protocol was modified without amend())")
        return errors

    def amend(self, changes: dict[str, Any], reason: str,
              has_results: bool = False, amended_by: str | None = None,
              amended_at: str | None = None) -> "Preregistration":
        """Amend the protocol with a mandatory change-log entry.

        After results exist, a reason is mandatory and the amendment is
        flagged ``after_results`` so reviewers can discount it. Direct
        attribute mutation instead of amend() breaks verify_hash().
        """
        if not changes:
            raise PreregistrationError("amend() called with no changes")
        if has_results and not (reason and reason.strip()):
            raise PreregistrationError(
                "cannot amend protocol after results exist without a "
                "recorded reason in the change log")
        unknown = set(changes) - set(self.__dataclass_fields__)  # type: ignore[attr-defined]
        if unknown:
            raise PreregistrationError(f"unknown preregistration fields: {sorted(unknown)}")
        if "registered_at" in changes or "claim_id" in changes:
            raise PreregistrationError(
                "registered_at/claim_id are immutable; register a new "
                "preregistration instead of rewriting history")
        old = {k: getattr(self, k) for k in changes}
        for k, v in changes.items():
            setattr(self, k, v)
        self.version += 1
        self.change_log.append({
            "version": self.version, "reason": reason,
            "after_results": bool(has_results),
            "amended_by": amended_by, "amended_at": amended_at or _now_iso(),
            "changed_fields": sorted(changes),
            "previous_values": {k: str(v)[:500] for k, v in old.items()},
        })
        self.content_hash = self.compute_hash()
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Preregistration":
        known = set(cls.__dataclass_fields__)  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


def enforce_experiment(evidence_level: str, claim_id: str,
                       preregistration: Preregistration | dict | None,
                       experiment_started_at: str | datetime | None = None,
                       mode: str = "raise") -> dict[str, Any]:
    """Gate an experiment run. Returns an allow/INVALID_RUN dict.

    mode="raise" (default): raise PreregistrationError when blocked.
    mode="invalid_run": return {"allowed": False, "status": "INVALID_RUN", ...}.
    """
    level = str(evidence_level or "E0").upper()
    started = _parse_ts(experiment_started_at) if experiment_started_at \
        else datetime.now(timezone.utc)

    def blocked(reason: str) -> dict[str, Any]:
        if mode == "raise":
            raise PreregistrationError(reason)
        return {"allowed": False, "status": "INVALID_RUN", "claim_id": claim_id,
                "evidence_level": level, "reason": reason}

    if level not in ENFORCED_LEVELS:
        return {"allowed": True, "status": "NOT_RUN", "claim_id": claim_id,
                "evidence_level": level,
                "reason": f"{level} exploratory run: preregistration not "
                          "required, result cannot be promoted past E1 "
                          "without one"}
    if preregistration is None:
        return blocked(f"{level} experiment for {claim_id} blocked: no "
                       "preregistration on record")
    prereg = preregistration if isinstance(preregistration, Preregistration) \
        else Preregistration.from_dict(preregistration)
    if prereg.claim_id != claim_id:
        return blocked(f"preregistration is for {prereg.claim_id}, "
                       f"not {claim_id}")
    errors = prereg.validate()
    if errors:
        return blocked(f"{level} experiment for {claim_id} blocked: "
                       + "; ".join(errors))
    if _parse_ts(prereg.registered_at) >= started:
        return blocked(
            f"{level} experiment for {claim_id} blocked: preregistration "
            f"registered_at {prereg.registered_at} is not before experiment "
            f"start {started.isoformat()} (post-hoc registration)")
    return {"allowed": True, "status": "NOT_RUN", "claim_id": claim_id,
            "evidence_level": level,
            "preregistration_hash": prereg.content_hash,
            "preregistration_version": prereg.version,
            "amended_after_results": any(
                e.get("after_results") for e in prereg.change_log),
            "reason": "valid preregistration predates experiment"}


class PreregistrationRegistry:
    """In-memory registry with JSON persistence (one file per claim)."""

    def __init__(self) -> None:
        self._by_claim: dict[str, Preregistration] = {}

    def register(self, prereg: Preregistration) -> Preregistration:
        errors = prereg.validate()
        if errors:
            raise PreregistrationError("; ".join(errors))
        existing = self._by_claim.get(prereg.claim_id)
        if existing and existing.content_hash != prereg.content_hash:
            raise PreregistrationError(
                f"{prereg.claim_id} already registered (hash "
                f"{existing.content_hash[:12]}…); use amend() with a "
                "change log instead of re-registering")
        self._by_claim[prereg.claim_id] = prereg
        return prereg

    def get(self, claim_id: str) -> Preregistration | None:
        return self._by_claim.get(claim_id)

    def save(self, directory: str | Path) -> list[Path]:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        out = []
        for claim_id, prereg in sorted(self._by_claim.items()):
            p = directory / f"{claim_id}.json"
            p.write_text(json.dumps(prereg.to_dict(), indent=2,
                                    ensure_ascii=False), encoding="utf-8")
            out.append(p)
        return out

    @classmethod
    def load(cls, directory: str | Path) -> "PreregistrationRegistry":
        reg = cls()
        directory = Path(directory)
        if directory.is_dir():
            for p in sorted(directory.glob("*.json")):
                try:
                    reg._by_claim[p.stem] = Preregistration.from_dict(
                        json.loads(p.read_text(encoding="utf-8")))
                except (OSError, ValueError, TypeError):
                    continue  # corrupt file: absent, enforcement will block
        return reg
