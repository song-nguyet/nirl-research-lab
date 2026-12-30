"""NIRL v3.1 package.

v3.1 adds, alongside the v3.0 ``core/``/``audit/``/``benchmarks/`` trees:

- ``nirl.domains`` — 16 structured research-domain definitions.
- ``nirl.universal_target_registry`` — registry for 15 target types.
- ``nirl.claim_intelligence`` — v3.1 claim records + status rules.
- ``nirl.schemas`` — JSON Schemas (target/claim/experiment/evidence).
- ``nirl.policies`` — evidence / security / review policies.

Compatibility note: the v3.0 CLI lives in the sibling module ``nirl.py``
(``pyproject.toml`` declares ``nirl = "nirl:main"``). A package directory
shadows a same-named module, so ``main`` is re-exported here by lazily
loading ``../nirl.py`` under a private name. The legacy file is not modified.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

__version__ = "3.1.0"
__all__ = ["__version__", "main"]


def _load_legacy_cli() -> Any:
    legacy = Path(__file__).resolve().parent.parent / "nirl.py"
    spec = importlib.util.spec_from_file_location("_nirl_legacy_cli", legacy)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise ImportError(f"cannot load legacy NIRL CLI from {legacy}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> Any:
    """Entry point preserved from v3.0 (``nirl.py:main``)."""
    return _load_legacy_cli().main()
