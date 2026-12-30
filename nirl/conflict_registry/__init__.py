"""Conflict-of-interest registry (NIRL v3.1).

A conflict exists when reviewer and author share identity, affiliation, or a
declared financial interest in the work under review. Declarations are
append-only in spirit: superseding entries keep the old one visible.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class ConflictDeclaration:
    person_id: str
    affiliations: list[str] = field(default_factory=list)
    financial_interests: list[str] = field(default_factory=list)
    relationships: list[str] = field(default_factory=list)  # person_ids
    declared_at: str = ""
    notes: str = ""


class ConflictRegistry:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self._declarations: list[ConflictDeclaration] = []
        if self.path and self.path.exists():
            for line in self.path.read_text().splitlines():
                if line.strip():
                    self._declarations.append(ConflictDeclaration(**json.loads(line)))

    def declare(self, decl: ConflictDeclaration) -> ConflictDeclaration:
        if not decl.person_id.strip():
            raise ValueError("person_id required")
        self._declarations.append(decl)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a") as fh:
                fh.write(json.dumps(asdict(decl)) + "\n")
        return decl

    def latest(self, person_id: str) -> ConflictDeclaration | None:
        for d in reversed(self._declarations):
            if d.person_id == person_id:
                return d
        return None

    def check(self, reviewer_id: str, author_ids: list[str],
              author_affiliations: list[str] | None = None) -> dict:
        """Return {'conflict': bool, 'reasons': [...]}. Unknown reviewer with
        no declaration is itself a reason at E4 (handled by caller level)."""
        reasons = []
        if reviewer_id in author_ids:
            reasons.append("reviewer is an author of the work (self-review)")
        decl = self.latest(reviewer_id)
        if decl:
            shared = set(decl.affiliations) & set(author_affiliations or [])
            if shared:
                reasons.append(f"shared affiliation: {sorted(shared)}")
            rel = set(decl.relationships) & set(author_ids)
            if rel:
                reasons.append(f"declared relationship with author(s): {sorted(rel)}")
            if decl.financial_interests:
                reasons.append(f"declared financial interests: {decl.financial_interests}")
        return {"conflict": bool(reasons), "reasons": reasons,
                "declaration_on_file": decl is not None}

    def public_view(self) -> list[dict]:
        """COI disclosures safe for the public portal (no notes field)."""
        return [{"person_id": d.person_id, "affiliations": d.affiliations,
                 "financial_interests": d.financial_interests,
                 "declared_at": d.declared_at} for d in self._declarations]
