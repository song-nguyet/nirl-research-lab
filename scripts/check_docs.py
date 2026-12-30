#!/usr/bin/env python3
"""Docs validation: required docs exist and relative .md links resolve."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = [
    "docs/INSTALL-PC.md", "docs/INSTALL-ANDROID.md", "docs/API.md",
    "docs/REPRODUCTION.md", "docs/REVIEW-TEMPLATE.md",
    "docs/CONFLICT-OF-INTEREST.md", "docs/THREAT-MODEL.md",
    "docs/BENCHMARK-PROTOCOLS.md", "deployments/README.md",
    "dashboard/README.md", "android/README.md",
]
LINK = re.compile(r"\]\(([^)#]+\.md)(?:#[^)]*)?\)")


def main() -> int:
    errors = []
    for rel in REQUIRED:
        if not (ROOT / rel).exists():
            errors.append(f"missing required doc: {rel}")
    for md in list((ROOT / "docs").glob("*.md")) + list((ROOT / "deployments").glob("*.md")):
        for target in LINK.findall(md.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://")):
                continue
            if not (md.parent / target).resolve().exists():
                errors.append(f"{md.relative_to(ROOT)}: broken link {target}")
    for e in errors:
        print("ERROR", e)
    print(f"docs check: {len(REQUIRED)} required, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
