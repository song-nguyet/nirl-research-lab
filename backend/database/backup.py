"""SQLite backup / restore with integrity verification.

Uses the sqlite3 online-backup API (safe while the DB is in use), then
verifies the copy with PRAGMA integrity_check + a table inventory.
PostgreSQL deployments should use pg_dump; these helpers refuse
non-SQLite URLs instead of silently doing the wrong thing.
"""
from __future__ import annotations

import hashlib
import shutil
import sqlite3
from pathlib import Path

from .models import ALL_TABLES


def sqlite_path_from_url(url: str) -> Path:
    if not url.startswith("sqlite:///"):
        raise ValueError(f"backup/restore helpers only support sqlite file URLs, got: {url!r}")
    raw = url[len("sqlite:///"):]
    if raw in (":memory:", ""):
        raise ValueError("cannot back up an in-memory SQLite database")
    return Path(raw)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sqlite(path: str | Path) -> dict:
    path = Path(path)
    if not path.is_file():
        return {"ok": False, "error": f"file not found: {path}", "tables": []}
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            tables = sorted(r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%'"))
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {"ok": False, "error": str(exc), "tables": []}
    missing = [t for t in ALL_TABLES if t not in tables]
    return {"ok": integrity == "ok" and not missing, "integrity": integrity,
            "tables": tables, "missing_tables": missing,
            "sha256": _sha256(path), "size_bytes": path.stat().st_size}


def backup_database(source_url: str, dest: str | Path) -> dict:
    src = sqlite_path_from_url(source_url)
    if not src.is_file():
        raise FileNotFoundError(f"source database not found: {src}")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    try:
        dst_conn = sqlite3.connect(dest)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
    finally:
        src_conn.close()
    result = verify_sqlite(dest)
    result.update({"backup_path": str(dest), "source": str(src)})
    if not result["ok"]:
        raise RuntimeError(f"backup verification failed: {result}")
    return result


def restore_database(backup: str | Path, target_url: str, *, overwrite: bool = False) -> dict:
    backup = Path(backup)
    check = verify_sqlite(backup)
    if not check["ok"]:
        raise RuntimeError(f"refusing to restore unverified backup: {check}")
    target = sqlite_path_from_url(target_url)
    if target.exists() and not overwrite:
        raise FileExistsError(f"target exists (pass overwrite=True): {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".restore-tmp")
    shutil.copyfile(backup, tmp)
    tmp.replace(target)  # atomic on same filesystem
    result = verify_sqlite(target)
    result.update({"restored_to": str(target), "from_backup": str(backup)})
    if not result["ok"]:
        raise RuntimeError(f"restore verification failed: {result}")
    return result
