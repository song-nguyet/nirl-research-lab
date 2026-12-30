"""Evidence Ledger (V2 append-only interface: append/append_record only;
no update/delete API exists by design — corrections are new records).

Evidence Ledger: append-only JSONL with SHA-256 hash chaining + Ed25519 signatures.

IMPORTANT (spec 5.8): SHA-256 hash chaining alone does NOT prevent tampering if an
attacker can rewrite the entire ledger and recompute hashes. That is why every record
is also Ed25519-signed with a lab key kept outside the repo, and independent backups /
external anchoring of the head hash are required for E4-grade evidence.
"""
import hashlib, json, os, platform, sys, time, uuid
from pathlib import Path
from . import ed25519

REQUIRED_FIELDS = ["experiment_id","claim_id","repository","commit_sha","source_hash",
    "environment","hardware","software_versions","dataset_hash","model_hash","command",
    "random_seed","timestamp","raw_result","log_hash","evidence_level","status",
    "reviewer","limitations"]
STATUSES = {"PASS","FAIL","INCONCLUSIVE","NOT_RUN","NOT_TESTABLE_YET","INVALID_RUN"}  # V3 spec 5.1
LEVELS = {"E0","E1","E2","E3","E4"}

def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def environment_info():
    return {"platform": platform.platform(), "python": sys.version.split()[0],
            "machine": platform.machine(), "cpu_count": os.cpu_count()}

class Ledger:
    def __init__(self, path, signing_seed: bytes | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.seed = signing_seed
        self.public_key = ed25519.keypair_from_seed(signing_seed)[1] if signing_seed else None

    def records(self):
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text().splitlines() if l.strip()]

    def head_hash(self):
        recs = self.records()
        return recs[-1]["record_hash"] if recs else "0"*64

    def append(self, record: dict) -> dict:
        rec = dict(record)
        rec.setdefault("experiment_id", uuid.uuid4().hex[:16])
        rec.setdefault("timestamp", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        rec.setdefault("environment", environment_info())
        rec.setdefault("hardware", platform.processor() or platform.machine())
        rec.setdefault("software_versions", {"python": sys.version.split()[0]})
        for f in REQUIRED_FIELDS:
            rec.setdefault(f, None)
        if rec["status"] not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        if rec["evidence_level"] not in LEVELS:
            raise ValueError(f"evidence_level must be one of {LEVELS}")
        if rec["status"] == "PASS" and not rec.get("raw_result"):
            raise ValueError("PASS requires an actually-run raw_result (spec rule)")
        rec["prev_hash"] = self.head_hash()
        body = {k: v for k, v in rec.items() if k not in ("record_hash","signature","public_key")}
        rec["record_hash"] = sha256_hex(canonical(body))
        if self.seed:
            rec["signature"] = ed25519.sign(self.seed, bytes.fromhex(rec["record_hash"])).hex()
            rec["public_key"] = self.public_key.hex()
        with self.path.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    # --- V2 append-only interface aliases ---
    def append_record(self, record: dict) -> dict:
        return self.append(record)

    def __len__(self):
        return len(self.records())

    def __iter__(self):
        return iter(self.records())

    def checkpoint(self) -> dict:
        from .schema import make_checkpoint
        return make_checkpoint(self)

    def verify(self, expected_public_key: bytes | None = None) -> dict:
        recs = self.records()
        prev = "0"*64
        errors = []
        for i, rec in enumerate(recs):
            if rec.get("prev_hash") != prev:
                errors.append(f"record {i}: prev_hash mismatch (chain broken)")
            body = {k: v for k, v in rec.items() if k not in ("record_hash","signature","public_key")}
            if sha256_hex(canonical(body)) != rec.get("record_hash"):
                errors.append(f"record {i}: record_hash mismatch (content altered)")
            if rec.get("signature"):
                pk = bytes.fromhex(rec["public_key"])
                if expected_public_key and pk != expected_public_key:
                    errors.append(f"record {i}: unexpected public key")
                if not ed25519.verify(pk, bytes.fromhex(rec["record_hash"]), bytes.fromhex(rec["signature"])):
                    errors.append(f"record {i}: signature invalid")
            prev = rec.get("record_hash", prev)
        return {"records": len(recs), "valid": not errors, "errors": errors, "head_hash": prev}
