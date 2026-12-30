"""Universal JSON Schemas for NIRL v3.1 records.

Files: ``target.schema.json``, ``claim.schema.json``,
``experiment.schema.json``, ``evidence.schema.json`` (draft 2020-12).
These are the interchange contract; the Python validators in
``nirl.universal_target_registry`` / ``nirl.claim_intelligence`` enforce the
same required fields plus rules JSON Schema cannot express (unique ids,
PASS gate, status transitions).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SCHEMA_NAMES = ("target", "claim", "experiment", "evidence")
_DIR = Path(__file__).parent


def load_schema(name: str) -> dict[str, Any]:
    if name not in SCHEMA_NAMES:
        raise KeyError(f"unknown schema {name!r}; expected one of {SCHEMA_NAMES}")
    return json.loads((_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def load_all_schemas() -> dict[str, dict[str, Any]]:
    return {name: load_schema(name) for name in SCHEMA_NAMES}


__all__ = ["SCHEMA_NAMES", "load_schema", "load_all_schemas"]
