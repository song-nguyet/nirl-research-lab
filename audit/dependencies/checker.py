"""Dependency audit (NIRL V2): pin check, license presence, secret scan.

Static, offline checks only (E0 signals): no network vulnerability lookup is
performed here — pair with pip-audit in CI for CVE data. Unpinned or
range-only dependencies are flagged because they make evidence runs
non-reproducible.
"""
import re
from pathlib import Path

from core.source_analyzer.analyzer import scan_secrets

_REQ = re.compile(r'^\s*"?([A-Za-z0-9_.\-]+)\s*(==|>=|<=|~=|!=|>|<)?\s*([^",\s\]]*)')


def _parse_specs(text):
    specs, seen = [], set()
    # quoted specs anywhere (pyproject arrays span lines / share lines)
    for name, op, ver in re.findall(
            r'"([A-Za-z0-9_.\-]+)\s*(==|>=|<=|~=|!=|>|<)\s*([^",\s\]]+)"', text):
        if name not in seen:
            seen.add(name)
            specs.append({"name": name, "operator": op, "version": ver,
                          "pinned": op == "=="})
    for line in text.splitlines():  # bare requirements.txt lines
        line = line.strip().strip(",")
        if not line or line.startswith(("#", "[")):
            continue
        m = _REQ.match(line)
        if m and m.group(1) not in seen and m.group(1).lower() not in (
                "name", "version", "description", "requires-python", "readme"):
            seen.add(m.group(1))
            specs.append({"name": m.group(1), "operator": m.group(2),
                          "version": m.group(3) or None,
                          "pinned": m.group(2) == "=="})
    return specs


def audit_dependencies(root):
    root = Path(root)
    files, specs = {}, []
    for name in ("pyproject.toml", "requirements.txt", "Cargo.toml", "package.json"):
        p = root / name
        if p.exists():
            text = p.read_text(errors="ignore")
            files[name] = len(text)
            if name in ("pyproject.toml", "requirements.txt"):
                for s in _parse_specs(text):
                    s["file"] = name
                    specs.append(s)
    # pyproject metadata lines (setuptools etc.) can false-positive; keep only
    # specs that look like dependencies (have an operator or are in requirements)
    specs = [s for s in specs if s["operator"] or s["file"] == "requirements.txt"]
    unpinned = [s for s in specs if not s["pinned"]]
    license_files = [p.name for p in root.iterdir()
                     if p.is_file() and p.name.upper().startswith(("LICENSE", "LICENCE", "COPYING"))]
    license_text = ""
    if license_files:
        license_text = (root / license_files[0]).read_text(errors="ignore")[:2000]
    license_kind = ("MIT" if "MIT License" in license_text or "Permission is hereby granted" in license_text
                    else "Apache-2.0" if "Apache License" in license_text
                    else "GPL" if "GNU GENERAL PUBLIC LICENSE" in license_text
                    else "unknown" if license_files else None)
    return {"root": str(root), "dependency_files": files,
            "dependencies": specs, "n_dependencies": len(specs),
            "unpinned": unpinned, "all_pinned": not unpinned,
            "license_files": license_files, "license_kind": license_kind,
            "secret_findings": scan_secrets(root),
            "evidence_level": "E0",
            "limitations": "Offline static check; no CVE lookup (use pip-audit in CI)."}
