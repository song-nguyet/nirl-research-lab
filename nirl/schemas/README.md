# NIRL v3.1 universal schemas

JSON Schema (draft 2020-12) interchange contract for v3.1 records:

| File | Record | Python counterpart |
|---|---|---|
| `target.schema.json` | universal registry target (15 types) | `nirl.universal_target_registry.validate_target` |
| `claim.schema.json` | claim (10 statuses) | `nirl.claim_intelligence.validate_claim` |
| `experiment.schema.json` | one experiment run against a claim/target | — (record shape only in v3.1) |
| `evidence.schema.json` | one evidence record, level E0–E4 | — (ledger keeps its own v3 schema) |

Rules JSON Schema cannot express live in Python: unique `target_id`,
claim status transitions, and the PASS gate (pre-registered acceptance
criteria, all met, plus ≥1 evidence record). Unknown facts are explicit
`null`; a missing field is invalid. Load via `nirl.schemas.load_schema(name)`.
