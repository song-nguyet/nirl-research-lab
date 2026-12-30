"""Evidence engine: append-only hash-chained Ed25519-signed ledger + schemas.

Trust limit: the local hash chain does not resist rewriting the entire
ledger; see core/evidence_engine/schema.py and evidence/schemas/README.md.
"""
from .ledger import Ledger, canonical, sha256_hex
from .schema import (export_ledger, import_ledger, make_checkpoint,
                     validate_claim, validate_evidence_record,
                     verify_checkpoint)

__all__ = ["Ledger", "canonical", "sha256_hex", "export_ledger",
           "import_ledger", "make_checkpoint", "validate_claim",
           "validate_evidence_record", "verify_checkpoint"]
