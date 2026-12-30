"""Reproduction manager (NIRL v3.1): self-contained, checksum-verified
reproduction bundles an independent party can run in a clean directory.

Bundle = zip with manifest.json (per-file SHA-256), INSTRUCTIONS.md,
REVIEWER-TEMPLATE.md, result-submission.schema.json, plus payload files.
Verification recomputes every checksum; extraction is zip-slip guarded.
"""
from __future__ import annotations

import hashlib
import json
import time
import zipfile
from pathlib import Path

from nirl.security_lab import PathGuard, scan_secrets

RESULT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "NIRL reproduction result submission",
    "type": "object",
    "required": ["claim_id", "reviewer_id", "verdict", "environment", "raw_result"],
    "properties": {
        "claim_id": {"type": "string"},
        "reviewer_id": {"type": "string"},
        "verdict": {"enum": ["CONFIRMED", "REJECTED", "INCONCLUSIVE"]},
        "environment": {"type": "object"},
        "raw_result": {"type": "object"},
        "limitations": {"type": "string"},
        "declaration": {"type": "object",
                        "required": ["identity", "expertise", "affiliations",
                                     "financial_interests", "conflicts",
                                     "scope", "methodology"]},
    },
}

REVIEWER_TEMPLATE = """# Independent reproduction statement
- Claim: {claim_id}
- Reviewer identity:
- Expertise:
- Affiliations:
- Financial interests: (write "none" if none)
- Conflicts of interest: (write "none" if none)
- Scope reproduced:
- Methodology:
- Environment (OS / Python / hardware):
- Result vs original:
- Verdict: CONFIRMED | REJECTED | INCONCLUSIVE
- Limitations:
"""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_bundle(dest_zip: str | Path, claim_id: str, payload_files: dict[str, bytes | str],
                  instructions: str, metadata: dict | None = None) -> dict:
    """Create a bundle. Refuses payloads containing apparent secrets."""
    files: dict[str, bytes] = {}
    for name, content in payload_files.items():
        data = content.encode() if isinstance(content, str) else bytes(content)
        findings = scan_secrets(data.decode("utf-8", "ignore"))
        if findings:
            raise ValueError(f"payload {name} appears to contain secrets: {findings}")
        if name.startswith("/") or ".." in Path(name).parts:
            raise ValueError(f"unsafe payload path: {name}")
        files[name] = data
    files["INSTRUCTIONS.md"] = instructions.encode()
    files["REVIEWER-TEMPLATE.md"] = REVIEWER_TEMPLATE.format(claim_id=claim_id).encode()
    files["result-submission.schema.json"] = json.dumps(RESULT_SCHEMA, indent=2).encode()
    manifest = {
        "bundle_version": "nirl-reproduction/3.1",
        "claim_id": claim_id,
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metadata": metadata or {},
        "files": {name: _sha256(data) for name, data in sorted(files.items())},
    }
    manifest["manifest_hash"] = _sha256(json.dumps(
        {k: v for k, v in manifest.items()}, sort_keys=True).encode())
    dest = Path(dest_zip)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in sorted(files.items()):
            zf.writestr(name, data)
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
    return manifest


def verify_bundle(bundle_zip: str | Path) -> dict:
    with zipfile.ZipFile(bundle_zip) as zf:
        names = set(zf.namelist())
        if "manifest.json" not in names:
            return {"valid": False, "reason": "manifest.json missing"}
        manifest = json.loads(zf.read("manifest.json"))
        body = {k: v for k, v in manifest.items() if k != "manifest_hash"}
        if _sha256(json.dumps(body, sort_keys=True).encode()) != manifest["manifest_hash"]:
            return {"valid": False, "reason": "manifest hash mismatch"}
        bad, missing = [], []
        for name, digest in manifest["files"].items():
            if name not in names:
                missing.append(name)
            elif _sha256(zf.read(name)) != digest:
                bad.append(name)
        extra = sorted(names - set(manifest["files"]) - {"manifest.json"})
    return {"valid": not (bad or missing), "claim_id": manifest["claim_id"],
            "files_checked": len(manifest["files"]), "checksum_mismatch": bad,
            "missing": missing, "extra_unlisted": extra,
            "manifest_hash": manifest["manifest_hash"]}


def extract_bundle(bundle_zip: str | Path, dest_dir: str | Path) -> dict:
    """Verify, then extract into a clean directory with traversal guard."""
    check = verify_bundle(bundle_zip)
    if not check["valid"]:
        raise ValueError(f"refusing to extract invalid bundle: {check}")
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    guard = PathGuard(dest)
    with zipfile.ZipFile(bundle_zip) as zf:
        for name in zf.namelist():
            target = guard.resolve_within(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(name))
    return {**check, "extracted_to": str(dest)}


def validate_result_submission(result: dict) -> dict:
    missing = [f for f in RESULT_SCHEMA["required"] if f not in result]
    errors = [f"missing field: {f}" for f in missing]
    if result.get("verdict") not in ("CONFIRMED", "REJECTED", "INCONCLUSIVE", None):
        errors.append("invalid verdict")
    decl = result.get("declaration") or {}
    for f in RESULT_SCHEMA["properties"]["declaration"]["required"]:
        if f not in decl:
            errors.append(f"declaration missing field: {f}")
    return {"valid": not errors, "errors": errors}
