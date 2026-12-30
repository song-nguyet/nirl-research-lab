"""JSON-Schema validation, export/import and signed checkpoints (NIRL V2).

TRUST LIMIT: the local SHA-256 hash chain does NOT resist an attacker who
rewrites the ENTIRE ledger and recomputes all hashes. Ed25519 signatures
require the lab seed to forge, and a signed checkpoint only adds security
when the checkpoint head hash is anchored outside this repository
(independent backup / public timestamp / third-party copy). Without
external anchoring the chain proves internal consistency, not history.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import ed25519
from .ledger import Ledger, canonical

_SCHEMA_DIR = Path(__file__).resolve().parents[2] / "evidence" / "schemas"
_cache: dict = {}


def load_schema(name: str) -> dict:
    if name not in _cache:
        _cache[name] = json.loads((_SCHEMA_DIR / name).read_text())
    return _cache[name]


def validate(obj, schema_name: str) -> list[str]:
    """Return list of validation errors (empty = valid)."""
    import jsonschema

    validator = jsonschema.Draft202012Validator(load_schema(schema_name))
    return [f"{'.'.join(str(p) for p in e.path) or '<root>'}: {e.message}"
            for e in sorted(validator.iter_errors(obj), key=lambda e: list(e.path))]


def validate_evidence_record(record: dict) -> list[str]:
    return validate(record, "evidence_record.schema.json")


def validate_claim(claim: dict) -> list[str]:
    return validate(claim, "claim.schema.json")


def validate_checkpoint(checkpoint: dict) -> list[str]:
    return validate(checkpoint, "checkpoint.schema.json")


# --- signed checkpoint -------------------------------------------------------

def make_checkpoint(ledger: Ledger) -> dict:
    """Sign {records, head_hash, timestamp} with the ledger's Ed25519 seed."""
    if not ledger.seed:
        raise ValueError("checkpoint requires a signing seed")
    body = {"checkpoint_version": 2,
            "ledger_records": len(ledger.records()),
            "head_hash": ledger.head_hash(),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    sig = ed25519.sign(ledger.seed, canonical(body))
    return {**body, "public_key": ledger.public_key.hex(), "signature": sig.hex()}


def verify_checkpoint(checkpoint: dict, ledger: Ledger | None = None) -> dict:
    errors = validate_checkpoint(checkpoint)
    body = {k: checkpoint[k] for k in
            ("checkpoint_version", "ledger_records", "head_hash", "timestamp")
            if k in checkpoint}
    sig_ok = False
    try:
        sig_ok = ed25519.verify(bytes.fromhex(checkpoint["public_key"]),
                                canonical(body),
                                bytes.fromhex(checkpoint["signature"]))
    except Exception:
        sig_ok = False
    if not sig_ok:
        errors.append("checkpoint signature invalid")
    matches_ledger = None
    if ledger is not None:
        recs = ledger.records()
        n = checkpoint.get("ledger_records", -1)
        # Append-only: checkpoint must be a prefix of the current ledger.
        matches_ledger = (0 <= n <= len(recs) and
                          (recs[n - 1]["record_hash"] if n else "0" * 64)
                          == checkpoint.get("head_hash"))
        if not matches_ledger:
            errors.append("checkpoint head is not a prefix of the ledger "
                          "(history rewritten or truncated)")
    return {"valid": not errors, "errors": errors,
            "signature_ok": sig_ok, "matches_ledger": matches_ledger}


# --- export / import (append-only interface) ---------------------------------

def export_ledger(ledger: Ledger, dest) -> dict:
    """Export records + verification summary as one JSON document."""
    doc = {"export_version": 2, "records": ledger.records(),
           "verification": ledger.verify()}
    Path(dest).write_text(json.dumps(doc, indent=2, ensure_ascii=False))
    return {"path": str(dest), "records": len(doc["records"]),
            "head_hash": doc["verification"]["head_hash"]}


def import_ledger(src, dest_path) -> Ledger:
    """Import an exported ledger into a NEW file after full verification.

    Refuses to overwrite a non-empty destination: import must never silently
    replace existing evidence (append-only rule).
    """
    doc = json.loads(Path(src).read_text())
    records = doc["records"] if isinstance(doc, dict) else doc
    dest = Path(dest_path)
    if dest.exists() and dest.read_text().strip():
        raise ValueError("destination ledger is non-empty; refusing to overwrite")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                            for r in records))
    ledger = Ledger(dest)
    result = ledger.verify()
    schema_errors = [e for r in records for e in validate_evidence_record(r)]
    if not result["valid"] or schema_errors:
        dest.unlink(missing_ok=True)
        raise ValueError(f"import rejected: chain={result['errors']} "
                         f"schema={schema_errors[:3]}")
    return ledger
