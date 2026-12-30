"""Lean 4 backend (NIRL v3): detect, never simulate.

Checked 2026-12-30 on this VM: no ``lean``/``lake`` on PATH and no
``~/.elan/bin`` — every check therefore returns NOT_RUN with install
guidance. A missing Lean is never reported as a passed (or failed) proof.
When Lean is present, a proof file is checked by actually running it.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

INSTALL_GUIDANCE = (
    "Lean 4 not found. Install elan (https://github.com/leanprover/elan): "
    "curl https://raw.githubusercontent.com/leanprover/elan/master/"
    "elan-init.sh -sSf | sh  — then `elan default leanprover/lean4:stable` "
    "and re-run. Until then formal (kernel-checked) proof status is NOT_RUN; "
    "symbolic/numerical results from symbolic.py remain available and are "
    "labelled as such."
)


def _find(tool: str) -> str | None:
    found = shutil.which(tool)
    if found:
        return found
    elan_bin = Path(os.environ.get("ELAN_HOME", Path.home() / ".elan")) / "bin" / tool
    return str(elan_bin) if elan_bin.exists() else None


def lean_capabilities() -> dict[str, Any]:
    lean, lake = _find("lean"), _find("lake")
    version = None
    if lean:
        try:
            proc = subprocess.run([lean, "--version"], capture_output=True,
                                  text=True, timeout=20)
            version = (proc.stdout or proc.stderr).strip().splitlines()[0] \
                if (proc.stdout or proc.stderr).strip() else None
        except (OSError, subprocess.TimeoutExpired):
            version = None
    return {"lean_available": lean is not None, "lean_path": lean,
            "lake_available": lake is not None, "lake_path": lake,
            "version": version,
            "status": "PASS" if lean else "NOT_RUN",
            "guidance": None if lean else INSTALL_GUIDANCE}


def check_lean_proof(source: str | None = None,
                     source_path: str | Path | None = None,
                     timeout: int = 120) -> dict[str, Any]:
    """Kernel-check a Lean proof by running ``lean`` on it.

    Exactly one of ``source`` (Lean code) / ``source_path`` (a .lean file).
    Returns formal_proof only on a real exit code 0 from the Lean binary.
    """
    caps = lean_capabilities()
    if not caps["lean_available"]:
        return {"check": "lean_proof", "status": "NOT_RUN",
                "classification": "NOT_RUN",
                "reason": "lean binary not installed; proof not checked, "
                          "not simulated",
                "guidance": INSTALL_GUIDANCE}
    if bool(source) == bool(source_path):
        raise ValueError("pass exactly one of source / source_path")
    tmp: Path | None = None
    try:
        if source_path:
            path = Path(source_path)
            if not path.exists():
                return {"check": "lean_proof", "status": "NOT_RUN",
                        "classification": "NOT_RUN",
                        "reason": f"proof file not found: {path}"}
        else:
            fd, name = tempfile.mkstemp(suffix=".lean", prefix="nirl-lean-")
            tmp = Path(name)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(source or "")
            path = tmp
        proc = subprocess.run([caps["lean_path"], str(path)],
                              capture_output=True, text=True, timeout=timeout)
        ok = proc.returncode == 0
        return {"check": "lean_proof",
                "status": "PASS" if ok else "FAIL",
                "classification": "formal_proof" if ok else "counterexample",
                "lean_version": caps["version"], "exit_code": proc.returncode,
                "stdout": proc.stdout[-4000:], "stderr": proc.stderr[-4000:]}
    except subprocess.TimeoutExpired:
        return {"check": "lean_proof", "status": "INCONCLUSIVE",
                "classification": "inconclusive",
                "reason": f"lean timed out after {timeout}s"}
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
