# audit/ (NIRL V2 structure)

V2 names are wrappers/aliases; legacy modules keep working (no import breaks):

| V2 | Legacy implementation |
|---|---|
| `audit/architecture/` | `audit/code_audit/checker.architecture_audit` |
| `audit/source_code/` | `audit/code_audit` + `core/source_analyzer` |
| `audit/mathematics/` | `audit/mathematical_audit` + `core/mathematical_engine` |
| `audit/security/` | `audit/security_audit` |
| `audit/scientific_claims/` | `audit/scientific_audit` (V2 claim fields) |
| `audit/dependencies/` | new: pin check, license, secret scan (offline E0) |
