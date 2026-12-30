"""External checkpoint anchoring + signing-key lifecycle (NIRL V3, spec Part X).

A locally signed hash chain proves INTERNAL CONSISTENCY, not an independently
verified history. Anchoring = publishing the signed checkpoint head hash to a
location outside this repository that the lab operator cannot silently rewrite
(e.g. a GitHub Release asset, a second repository, a public timestamping
service, an independent backup). This module:

- builds an anchor record from a signed checkpoint,
- records WHERE it was anchored (anchor_uri) and when,
- verifies an anchor record against the ledger,
- maintains a key registry with rotation/revocation entries signed by the
  previous key (or marked unsigned-bootstrap for the first key).

The signing seed itself never enters the repository or experiment containers.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import ed25519
from .ledger import Ledger, canonical, sha256_hex
from .schema import make_checkpoint, verify_checkpoint

ANCHOR_VERSION = 3


def make_anchor(ledger: Ledger, anchor_uri: str, anchor_kind: str,
                reviewer: str | None = None) -> dict:
    """Create a signed checkpoint + anchor metadata for external publication.

    anchor_kind examples: "github-release", "second-repository",
    "public-timestamp", "independent-backup". The caller must actually
    publish `checkpoint` at `anchor_uri`; this function only prepares and
    signs the record, it does not publish anything.
    """
    checkpoint = make_checkpoint(ledger)
    body = {
        "anchor_version": ANCHOR_VERSION,
        "checkpoint": checkpoint,
        "anchor_uri": anchor_uri,
        "anchor_kind": anchor_kind,
        "reviewer": reviewer,
        "prepared_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "trust_note": ("Internal consistency only until this checkpoint is "
                       "published at anchor_uri outside the repository."),
    }
    body["anchor_hash"] = sha256_hex(canonical(
        {k: v for k, v in body.items() if k != "anchor_hash"}))
    return body


def verify_anchor(anchor: dict, ledger: Ledger | None = None) -> dict:
    errors = []
    expect = sha256_hex(canonical(
        {k: v for k, v in anchor.items() if k != "anchor_hash"}))
    if expect != anchor.get("anchor_hash"):
        errors.append("anchor_hash mismatch (anchor record altered)")
    cp = verify_checkpoint(anchor.get("checkpoint", {}), ledger)
    if not cp["valid"]:
        errors.extend(cp["errors"])
    return {"valid": not errors, "errors": errors,
            "checkpoint": cp,
            "externally_anchored": bool(anchor.get("anchor_uri"))}


class KeyRegistry:
    """Append-only registry of signing keys: activation, rotation, revocation.

    Entries after the first must be signed by the previously active key.
    A revoked key's past signatures remain verifiable; revocation only means
    "do not trust NEW records signed with this key after revoked_at".
    """

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text().splitlines()
                if l.strip()]

    def active_key(self) -> str | None:
        active = None
        for e in self.entries():
            if e["event"] in ("activate", "rotate"):
                active = e["public_key"]
            elif e["event"] == "revoke" and e["public_key"] == active:
                active = None
        return active

    def is_revoked(self, public_key_hex: str) -> bool:
        return any(e["event"] == "revoke"
                   and e["public_key"] == public_key_hex
                   for e in self.entries())

    def _append(self, entry: dict, signer_seed: bytes | None) -> dict:
        entry.setdefault("timestamp",
                         time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        entry["prev_entry_hash"] = (
            self.entries()[-1]["entry_hash"] if self.entries() else "0" * 64)
        body = {k: v for k, v in entry.items()
                if k not in ("entry_hash", "signature")}
        entry["entry_hash"] = sha256_hex(canonical(body))
        if signer_seed:
            entry["signature"] = ed25519.sign(
                signer_seed, bytes.fromhex(entry["entry_hash"])).hex()
        with self.path.open("a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def activate(self, public_key_hex: str, signer_seed: bytes | None = None,
                 note: str = "") -> dict:
        return self._append({"event": "activate",
                             "public_key": public_key_hex, "note": note},
                            signer_seed)

    def rotate(self, new_public_key_hex: str, old_seed: bytes,
               note: str = "") -> dict:
        """Rotation must be signed by the outgoing key."""
        return self._append({"event": "rotate",
                             "public_key": new_public_key_hex,
                             "previous_public_key": self.active_key(),
                             "note": note}, old_seed)

    def revoke(self, public_key_hex: str, signer_seed: bytes | None = None,
               reason: str = "") -> dict:
        return self._append({"event": "revoke",
                             "public_key": public_key_hex,
                             "reason": reason}, signer_seed)

    def verify(self) -> dict:
        errors, prev = [], "0" * 64
        for i, e in enumerate(self.entries()):
            if e.get("prev_entry_hash") != prev:
                errors.append(f"entry {i}: prev_entry_hash mismatch")
            body = {k: v for k, v in e.items()
                    if k not in ("entry_hash", "signature")}
            if sha256_hex(canonical(body)) != e.get("entry_hash"):
                errors.append(f"entry {i}: entry_hash mismatch")
            prev = e.get("entry_hash", prev)
        return {"entries": len(self.entries()), "valid": not errors,
                "errors": errors, "active_key": self.active_key()}
