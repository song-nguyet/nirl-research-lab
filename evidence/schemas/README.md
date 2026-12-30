# Evidence schemas (NIRL V2)

- `evidence_record.schema.json` — one append-only ledger record.
- `claim.schema.json` — one claim-registry entry (all V2 fields required).
- `checkpoint.schema.json` — signed ledger checkpoint (head hash + count).

Validation lives in `core/evidence_engine/schema.py`.

**Trust limit (read before relying on the ledger):** the local SHA-256 hash
chain does **not** resist an attacker who can rewrite the *entire* ledger
and recompute every hash. Ed25519 signatures raise the bar to possession of
the lab signing seed, and a signed checkpoint only helps if the checkpoint
(head hash) is anchored *outside* this repo (independent backup, public
timestamp, third-party copy). Without external anchoring, the chain proves
internal consistency, not history.
