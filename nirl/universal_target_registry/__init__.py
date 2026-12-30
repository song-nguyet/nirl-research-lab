"""Universal target registry (NIRL v3.1).

One registry for every auditable thing: repositories, models, datasets,
claims, hardware, protocols... 15 target types, one record shape:

    target_id, name, description, type, source_url, owner, version,
    license, date_registered, provenance, domain, related_claims,
    audit_status, evidence_references

Unknown facts are explicit ``None`` (never invented); every field must be
present. ``UniversalTargetRegistry`` validates records, enforces unique
``target_id`` and persists to JSON (``targets.json`` beside this module is
the seeded registry: the 16 song-nguyet neuralese repositories from
``evidence/manifests/scan.json`` plus locally-evidenced model/protocol/
benchmark targets — see ``provenance`` of each record).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "3.1"
DEFAULT_PATH = Path(__file__).with_name("targets.json")

TARGET_TYPES = (
    "repository", "source_code", "software_package", "api", "ai_model",
    "model_weights", "dataset", "mathematical_claim", "scientific_hypothesis",
    "research_paper", "hardware_device", "cryptographic_protocol",
    "benchmark", "experimental_result", "product_technical_system",
)
AUDIT_STATUSES = ("REGISTERED", "AUDITING", "AUDITED", "RE_AUDIT_DUE",
                  "ARCHIVED", "UNKNOWN")
REQUIRED_FIELDS = (
    "target_id", "name", "description", "type", "source_url", "owner",
    "version", "license", "date_registered", "provenance", "domain",
    "related_claims", "audit_status", "evidence_references",
)
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class RegistryError(ValueError):
    """Raised on invalid records or duplicate target ids."""


def validate_target(target: Any) -> list[str]:
    """Return validation problems for one record (empty list = valid)."""
    if not isinstance(target, dict):
        return ["target is not an object"]
    problems = [f"missing field: {f}" for f in REQUIRED_FIELDS if f not in target]
    if problems:
        return problems
    if not isinstance(target["target_id"], str) or not _ID_RE.match(target["target_id"]):
        problems.append(f"invalid target_id: {target['target_id']!r}")
    if target["type"] not in TARGET_TYPES:
        problems.append(f"invalid type: {target['type']!r}")
    if target["audit_status"] not in AUDIT_STATUSES:
        problems.append(f"invalid audit_status: {target['audit_status']!r}")
    if not isinstance(target["name"], str) or not target["name"].strip():
        problems.append("name must be a non-empty string")
    if not isinstance(target["date_registered"], str) or not _DATE_RE.match(target["date_registered"]):
        problems.append("date_registered must be YYYY-MM-DD")
    for f in ("description", "source_url", "owner", "version", "license",
              "provenance", "domain"):
        if target[f] is not None and not isinstance(target[f], str):
            problems.append(f"{f} must be a string or null")
    for f in ("related_claims", "evidence_references"):
        if not isinstance(target[f], list) or not all(
                isinstance(x, str) for x in target[f]):
            problems.append(f"{f} must be a list of strings")
    return problems


class UniversalTargetRegistry:
    """In-memory registry with JSON persistence and unique-id enforcement."""

    def __init__(self, targets: Iterable[dict[str, Any]] = ()) -> None:
        self._targets: dict[str, dict[str, Any]] = {}
        for t in targets:
            self.register(t)

    def __len__(self) -> int:
        return len(self._targets)

    def __contains__(self, target_id: str) -> bool:
        return target_id in self._targets

    def register(self, target: dict[str, Any], *, replace: bool = False) -> dict[str, Any]:
        problems = validate_target(target)
        if problems:
            raise RegistryError("; ".join(problems))
        tid = target["target_id"]
        if tid in self._targets and not replace:
            raise RegistryError(f"duplicate target_id: {tid}")
        self._targets[tid] = json.loads(json.dumps(target))  # deep copy, JSON-safe
        return self._targets[tid]

    def get(self, target_id: str) -> dict[str, Any]:
        return json.loads(json.dumps(self._targets[target_id]))

    def list(self, *, type: str | None = None, domain: str | None = None,
             audit_status: str | None = None) -> list[dict[str, Any]]:
        out = [self.get(tid) for tid in sorted(self._targets)]
        if type is not None:
            out = [t for t in out if t["type"] == type]
        if domain is not None:
            out = [t for t in out if t["domain"] == domain]
        if audit_status is not None:
            out = [t for t in out if t["audit_status"] == audit_status]
        return out

    def to_dict(self) -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION,
                "target_types": list(TARGET_TYPES),
                "targets": self.list()}

    def save(self, path: str | Path = DEFAULT_PATH) -> Path:
        path = Path(path)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: str | Path = DEFAULT_PATH) -> "UniversalTargetRegistry":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        records = data["targets"] if isinstance(data, dict) else data
        return cls(records)  # register() re-validates + enforces uniqueness


def load_default_registry() -> UniversalTargetRegistry:
    return UniversalTargetRegistry.load(DEFAULT_PATH)


__all__ = ["TARGET_TYPES", "AUDIT_STATUSES", "REQUIRED_FIELDS", "SCHEMA_VERSION",
           "DEFAULT_PATH", "RegistryError", "validate_target",
           "UniversalTargetRegistry", "load_default_registry"]
