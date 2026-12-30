"""Evidence engine extension (NIRL v3.1) over the v3.0 ledger.

Read-only access to evidence/claims.json + evidence/ledger/ledger.jsonl,
Ed25519-signed manifests (reusing core.evidence_engine.ed25519), an external
anchored-checkpoint interface, and export/import of evidence packages.
This module NEVER appends to the ledger.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Protocol

REPO_ROOT = Path(__file__).resolve().parents[2]


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()


def load_claims(root: str | Path | None = None) -> list[dict]:
    path = Path(root or REPO_ROOT) / "evidence" / "claims.json"
    return json.loads(path.read_text()) if path.exists() else []


def load_ledger(root: str | Path | None = None) -> list[dict]:
    path = Path(root or REPO_ROOT) / "evidence" / "ledger" / "ledger.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def ledger_head(records: list[dict]) -> str:
    return records[-1]["record_hash"] if records else "0" * 64


def verify_chain(records: list[dict]) -> dict:
    """Recompute hash chain (signature check delegated to v3.0 Ledger.verify
    when available; chain linkage is checked here independently)."""
    prev = "0" * 64
    for i, rec in enumerate(records):
        if rec.get("prev_hash") != prev:
            return {"valid": False, "records": len(records), "failed_at": i,
                    "reason": "prev_hash linkage broken"}
        body = {k: v for k, v in rec.items()
                if k not in ("record_hash", "signature", "public_key")}
        if hashlib.sha256(_canonical(body)).hexdigest() != rec.get("record_hash"):
            return {"valid": False, "records": len(records), "failed_at": i,
                    "reason": "record_hash mismatch"}
        prev = rec["record_hash"]
    return {"valid": True, "records": len(records), "head_hash": prev}


# ------------------------------------------------------------ signed manifest
def signed_manifest(files: dict[str, bytes], signing_seed: bytes | None = None,
                    metadata: dict | None = None) -> dict:
    from core.evidence_engine import ed25519
    manifest = {
        "manifest_version": "nirl-signed-manifest/3.1",
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metadata": metadata or {},
        "files": {n: hashlib.sha256(d).hexdigest() for n, d in sorted(files.items())},
    }
    manifest["manifest_hash"] = hashlib.sha256(_canonical(manifest)).hexdigest()
    if signing_seed:
        _sk, pk = ed25519.keypair_from_seed(signing_seed)
        manifest["public_key"] = pk.hex()
        manifest["signature"] = ed25519.sign(
            signing_seed, bytes.fromhex(manifest["manifest_hash"])).hex()
    return manifest


def verify_signed_manifest(manifest: dict, files: dict[str, bytes] | None = None) -> dict:
    from core.evidence_engine import ed25519
    body = {k: v for k, v in manifest.items()
            if k not in ("manifest_hash", "signature", "public_key")}
    hash_ok = hashlib.sha256(_canonical(body)).hexdigest() == manifest.get("manifest_hash")
    sig_ok = None
    if manifest.get("signature") and manifest.get("public_key"):
        sig_ok = ed25519.verify(bytes.fromhex(manifest["public_key"]),
                                bytes.fromhex(manifest["manifest_hash"]),
                                bytes.fromhex(manifest["signature"]))
    files_ok = None
    if files is not None:
        files_ok = all(hashlib.sha256(files[n]).hexdigest() == h
                       for n, h in manifest["files"].items() if n in files) \
            and set(files) == set(manifest["files"])
    valid = hash_ok and (sig_ok is not False) and (files_ok is not False)
    return {"valid": valid, "hash_ok": hash_ok, "signature_ok": sig_ok,
            "files_ok": files_ok}


# ------------------------------------------------------- external anchoring
class AnchorBackend(Protocol):
    """Interface for publishing a checkpoint outside the repository
    (e.g. GitHub release, RFC3161 TSA, transparency log). Implementations
    must return a receipt; this package ships only a local-file backend and
    does not pretend a local file is an external anchor."""
    def publish(self, checkpoint: dict) -> dict: ...
    def fetch(self, receipt: dict) -> dict: ...


class LocalFileAnchor:
    """Dev/test backend. NOT an external anchor — labelled as such."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def publish(self, checkpoint: dict) -> dict:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(checkpoint, indent=2))
        return {"backend": "local-file", "external": False, "path": str(self.path),
                "checkpoint_hash": hashlib.sha256(_canonical(checkpoint)).hexdigest()}

    def fetch(self, receipt: dict) -> dict:
        return json.loads(self.path.read_text())


def make_checkpoint(records: list[dict], signing_seed: bytes | None = None) -> dict:
    from core.evidence_engine import ed25519
    cp = {"checkpoint_version": "nirl-checkpoint/3.1",
          "ledger_records": len(records), "head_hash": ledger_head(records),
          "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    cp["checkpoint_hash"] = hashlib.sha256(_canonical(cp)).hexdigest()
    if signing_seed:
        _sk, pk = ed25519.keypair_from_seed(signing_seed)
        cp["public_key"] = pk.hex()
        cp["signature"] = ed25519.sign(
            signing_seed, bytes.fromhex(cp["checkpoint_hash"])).hex()
    return cp


def verify_checkpoint(checkpoint: dict, records: list[dict]) -> dict:
    from core.evidence_engine import ed25519
    body = {k: v for k, v in checkpoint.items()
            if k not in ("checkpoint_hash", "signature", "public_key")}
    hash_ok = hashlib.sha256(_canonical(body)).hexdigest() == checkpoint.get("checkpoint_hash")
    sig_ok = None
    if checkpoint.get("signature") and checkpoint.get("public_key"):
        sig_ok = ed25519.verify(bytes.fromhex(checkpoint["public_key"]),
                                bytes.fromhex(checkpoint["checkpoint_hash"]),
                                bytes.fromhex(checkpoint["signature"]))
    head_ok = checkpoint.get("head_hash") == ledger_head(records) \
        and checkpoint.get("ledger_records") == len(records)
    return {"valid": bool(hash_ok and head_ok and sig_ok is not False),
            "hash_ok": hash_ok, "signature_ok": sig_ok, "head_matches_ledger": head_ok}


# -------------------------------------------------------------- export/import
def export_package(dest: str | Path, root: str | Path | None = None,
                   signing_seed: bytes | None = None) -> dict:
    claims, records = load_claims(root), load_ledger(root)
    payload = {"claims.json": json.dumps(claims, indent=2).encode(),
               "ledger.jsonl": ("\n".join(json.dumps(r) for r in records)).encode()}
    package = {"package_version": "nirl-evidence-export/3.1",
               "claims": claims, "ledger_records": records,
               "chain_verification": verify_chain(records),
               "manifest": signed_manifest(payload, signing_seed,
                                           {"claims": len(claims),
                                            "ledger_records": len(records)})}
    Path(dest).write_text(json.dumps(package, indent=2))
    return {"claims": len(claims), "ledger_records": len(records),
            "chain_valid": package["chain_verification"]["valid"]}


def import_package(src: str | Path) -> dict:
    package = json.loads(Path(src).read_text())
    records = package.get("ledger_records", [])
    chain = verify_chain(records)
    payload = {"claims.json": json.dumps(package.get("claims", []), indent=2).encode(),
               "ledger.jsonl": ("\n".join(json.dumps(r) for r in records)).encode()}
    manifest = verify_signed_manifest(package.get("manifest", {}), payload)
    return {"valid": bool(chain["valid"] and manifest["valid"]),
            "claims": len(package.get("claims", [])), "ledger_records": len(records),
            "chain": chain, "manifest": manifest}
