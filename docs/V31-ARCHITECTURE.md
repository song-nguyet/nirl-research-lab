# NIRL v3.1 architecture

v3.1 generalises NIRL from "audit the neuralese repos" to a universal
research-verification lab, without touching the v3.0 trees (`core/`,
`audit/`, `benchmarks/`, `evidence/`, `backend/`, `dashboard/`). All v3.1
code lives in the new `nirl/` package; the v3.0 CLI module `nirl.py` is
unchanged and `nirl/__init__.py` re-exports its `main()` so the
`nirl = "nirl:main"` entry point keeps working.

## Components

| Component | Contents |
|---|---|
| `nirl/domains/` | 16 research domains as structured data (methodology, benchmark protocols, required reviewers, evidence records, checkable acceptance criteria, falsification conditions) + generated `README.md`/`domains.json` |
| `nirl/universal_target_registry/` | Registry for 15 target types (repository … product/technical system); validation, unique ids, JSON persistence; seeded `targets.json` (22 targets) |
| `nirl/claim_intelligence/` | Claim records (spec §4 fields), 10 statuses, transition rules, PASS gate; `claims-v31.json` = migrated 22 legacy claims |
| `nirl/schemas/` | JSON Schema (2020-12) for target / claim / experiment / evidence |
| `nirl/policies/` | Evidence, security and review policies (markdown + machine-checkable core rules) |

## Domains (16)
AI/ML · Neuralese/cognitive · Mathematics/formal · Physics/quantum ·
Photonic/optical · CS/distributed · Cryptography/privacy ·
Robotics/embodied · Hardware GPU/NPU/FPGA/ASIC · Scientific computing/HPC ·
Computational biology/neuroscience · Cybersecurity/adversarial ·
Energy/materials · Data science/statistics · Software engineering/PL ·
HCI/edge AI. Each domain's acceptance criteria are written to be
pre-registered verbatim into a claim record.

## Data flow
```
target registered (registry, unique id, provenance)
  -> claim registered against target + domain (exact text, hypothesis,
     falsification, pre-registered acceptance criteria)
  -> experiment run in sandbox (experiment.schema.json record)
  -> evidence record (E0-E4) appended to signed ledger
  -> domain-required reviewers sign off (reviewer_records on the claim)
  -> status transition; PASS only if criteria pre-registered + all met
     + >=1 evidence record (enforced in code, not by convention)
```

## Invariants
- Unknown facts are explicit `null`, never invented (licenses, owners,
  criteria). Missing field = invalid record.
- Failed results and retracted claims are kept, never deleted.
- Untrusted code runs only in the fail-closed sandbox; no isolation ⇒
  `NOT_RUN` (see `nirl/policies/security.md`).
- The evidence ledger is append-only and was **not** modified by v3.1
  seeding/migration.
