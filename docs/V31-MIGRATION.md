# NIRL v3.0 → v3.1 migration

## What changed
- New package `nirl/` (domains, universal target registry, claim
  intelligence, schemas, policies). No v3.0 file was modified; the legacy
  CLI `nirl.py` still provides `main()`, re-exported by `nirl/__init__.py`
  because a package directory shadows a same-named module.
- `pyproject.toml` is unchanged in this step: packaging the new `nirl/`
  package (vs `py-modules = ["nirl"]`) is a coordinator decision at
  release time; imports work from a source checkout (`pythonpath = ["."]`).

## Targets seeded (`nirl/universal_target_registry/targets.json`, 22)
- **16 repositories** of song-nguyet (holoneuralese, neuralese-sdk,
  jko-neuralese, neuralese-stego-sspj, neuralese-pocket-lab,
  sheaf-neuralese, koopman-neuralese, axiom-latentshark,
  universal-cognitive-bus, quantum-fisher-neuralese,
  yang-mills-rg-neuralese, ads-cft-neuralese, category-topos-neuralese,
  jepa-neuralese, song-nguyet.github.io, song-nguyet) with commit SHA,
  description and license copied from `evidence/manifests/scan.json`
  (`song-nguyet` has no license in the scan ⇒ `license: null`).
- **6 further targets with real evidence on the lab VM/repo**: OLMoE-1B-7B,
  Bonsai-4B and Qwen2.5-1.5B GGUF weights (local paths, sizes in
  `provenance`, license unrecorded ⇒ `null`), the NTP v0.4 cryptographic
  protocol, the phase 3–4 benchmark suites, and the v3 raw-results file.
  No target was registered on the basis of a name alone.

## Claims migrated (`nirl/claim_intelligence/claims-v31.json`, 22)
Source: `evidence/claims.json`. Status mapping preserves the original
verdict in `legacy_verdict`: CONFIRMED→PASS (10), REJECTED→FAIL (8),
INCONCLUSIVE→INCONCLUSIVE (3), NOT_RUN→NOT_RUN (1).

Honesty notes:
- `hypothesis`, `assumptions`, `expected_measurable_outcome`,
  `falsification_conditions` and `acceptance_criteria` were **not recorded**
  in the source; they are `null` and listed in `missing_fields`. Nothing
  was back-filled or invented.
- Migrated PASS statuses are therefore grandfathered legacy verdicts, not
  v3.1 PASS-gate passes; each record says so in `migration_note`. Any
  future transition to PASS must satisfy the gate (pre-registered criteria,
  all met, ≥1 evidence record).
- The evidence ledger was not appended to during migration.

## Compatibility
- v3.0 consumers of `evidence/claims.json`, `core/claim_intelligence/` and
  `evidence/schemas/` are unaffected; v3.1 records are additional files.
- `tests/test_v31_registry.py` covers domains, registry, claims, schemas,
  policies and the legacy-CLI re-export.
