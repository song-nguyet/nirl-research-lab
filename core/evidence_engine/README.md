# core/evidence_engine (NIRL V2)

Append-only JSONL ledger: SHA-256 hash chain + Ed25519 signature per record
(`ledger.py`, `ed25519.py`), JSON-Schema validation, export/import and
signed checkpoints (`schema.py`, schemas in `evidence/schemas/`).

**The local hash chain does not resist an attacker who rewrites the entire
ledger and recomputes every hash.** Signatures require the lab seed to
forge; a signed checkpoint only helps if its head hash is anchored outside
this repo (independent backup / public timestamp / third-party copy).
Corrections are appended as new records — there is no update/delete API.
