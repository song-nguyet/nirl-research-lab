"""Dataset registration, versioning, integrity, leakage and sensitivity checks.

Unknown provenance is recorded as unknown (license=None, source notes) rather
than invented. Hashes are SHA-256 over the file bytes.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

_SENSITIVE_PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "ssn_like": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "api_key_like": re.compile(r"\b(sk|pk|ghp|AKIA)[-_][A-Za-z0-9]{16,}\b"),
    "credit_card_like": re.compile(r"\b(?:\d[ -]?){13,16}\b"),
}


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def describe_npz(path) -> dict:
    with np.load(path, allow_pickle=False) as data:
        return {k: {"shape": list(data[k].shape), "dtype": str(data[k].dtype)}
                for k in data.files}


class DatasetRegistry:
    """In-memory registry with JSON save/load; versions are content-addressed."""

    def __init__(self):
        self._records: dict[str, dict] = {}

    def register(self, name: str, path, source: str, license: str | None = None,
                 notes: str = "") -> dict:
        p = Path(path)
        if not p.exists():
            return {"name": name, "status": "NOT_RUN",
                    "reason": f"file not present: {path}", "source": source,
                    "license": license}
        digest = sha256_file(p)
        record = {
            "name": name, "path": str(p), "sha256": digest,
            "size_bytes": p.stat().st_size, "source": source,
            "license": license,  # None = unknown, never guessed
            "notes": notes,
            "version": digest[:12],
            "registered_at": datetime.now(timezone.utc).isoformat(),
            "status": "REGISTERED",
        }
        if p.suffix == ".npz":
            record["arrays"] = describe_npz(p)
        existing = self._records.get(name)
        if existing and existing.get("sha256") != digest:
            record["supersedes_version"] = existing.get("version")
        self._records[name] = record
        return record

    def get(self, name: str) -> dict | None:
        return self._records.get(name)

    def verify_integrity(self, name: str) -> dict:
        rec = self._records.get(name)
        if not rec or rec.get("status") != "REGISTERED":
            return {"name": name, "valid": False, "reason": "not registered"}
        current = sha256_file(rec["path"])
        return {"name": name, "valid": current == rec["sha256"],
                "registered_sha256": rec["sha256"], "current_sha256": current}

    def save(self, path) -> None:
        Path(path).write_text(json.dumps(self._records, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path) -> "DatasetRegistry":
        reg = cls()
        reg._records = json.loads(Path(path).read_text(encoding="utf-8"))
        return reg


def row_hashes(matrix) -> list[str]:
    arr = np.ascontiguousarray(np.asarray(matrix))
    return [hashlib.sha256(row.tobytes()).hexdigest() for row in arr]


def leakage_check(train, test) -> dict:
    """Exact-row overlap between splits (near-duplicates are out of scope)."""
    train_hashes, test_hashes = set(row_hashes(train)), row_hashes(test)
    overlap = sum(1 for h in test_hashes if h in train_hashes)
    return {"train_rows": int(len(train)), "test_rows": int(len(test)),
            "exact_overlap_rows": int(overlap),
            "leakage_detected": overlap > 0,
            "scope": "exact row hashes only; near-duplicate leakage not checked"}


def duplicate_check(matrix) -> dict:
    hashes = row_hashes(matrix)
    return {"rows": len(hashes), "unique_rows": len(set(hashes)),
            "duplicate_rows": len(hashes) - len(set(hashes))}


def deterministic_split(n: int, seed: int = 0, test_fraction: float = 0.2) -> dict:
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n)
    n_test = int(round(n * test_fraction))
    return {"seed": seed, "test_fraction": test_fraction,
            "test_idx": sorted(perm[:n_test].tolist()),
            "train_idx": sorted(perm[n_test:].tolist())}


def sensitive_scan(texts) -> dict:
    """Regex scan for common sensitive-data shapes. Counts only, no excerpts."""
    texts = list(texts)
    counts = {k: 0 for k in _SENSITIVE_PATTERNS}
    for text in texts:
        for kind, pattern in _SENSITIVE_PATTERNS.items():
            counts[kind] += len(pattern.findall(str(text)))
    return {"documents_scanned": len(texts),
            "matches_by_kind": counts,
            "scope": "regex shapes only; absence of matches is not proof of safety"}
