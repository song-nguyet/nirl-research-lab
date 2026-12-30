"""OriginalCodeAdapter contract (NIRL v3).

An adapter wraps one original repository snapshot so the lab can verify and
(optionally) execute it without ever modifying the original:

    prepare(snapshot_dir, artifact_dir)  # local snapshot only, no network
    verify_source(manifest, commit_sha)  # SHA-256 manifest must match exactly
    run(argv)                            # fail-closed Docker sandbox only
    collect_artifacts()                  # hash whatever the run produced
    cleanup()                            # artifacts only; source untouched

Fail-closed rules:
- ``prepare`` never downloads anything; the snapshot must already exist.
- ``run`` refuses (``status="NOT_RUN"``) unless ``verify_source`` passed,
  and delegates to ``core.experiment_runner.sandbox.run_untrusted``, which
  itself returns NOT_RUN when Docker is unavailable. There is no host
  fallback path for original/untrusted code.
- The snapshot is treated read-only: prepare/verify only read it, and the
  sandbox mounts it ``:ro``. Read-only-ness is checked via permission bits
  (a write probe would itself modify the snapshot, and as root it would
  succeed even on 0o444 files, so bits are the honest signal).
"""
import hashlib
import json
import re
import shutil
from abc import ABC
from pathlib import Path

from core.experiment_runner.sandbox import POLICY_VERSION, run_untrusted

_COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")
# Paths ignored when comparing a snapshot against its manifest: VCS metadata
# and bytecode caches are not part of the audited source.
_IGNORED_PARTS = {".git", "__pycache__"}


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _iter_source_files(root):
    for p in sorted(root.rglob("*")):
        if p.is_file() and not (_IGNORED_PARTS & set(p.relative_to(root).parts)):
            yield p


def _normalize_manifest(manifest):
    """Accept local_manifest() format, a list of entries, or {path: sha256}.
    Returns (entries, commit_sha_or_None)."""
    commit = None
    if isinstance(manifest, dict):
        commit = manifest.get("commit_sha") or manifest.get("commit")
        if "entries" in manifest:
            entries = manifest["entries"]
        else:
            entries = [{"path": k, "sha256": v} for k, v in manifest.items()
                       if k not in ("commit_sha", "commit", "manifest_sha256",
                                    "root", "repository")]
    elif isinstance(manifest, (list, tuple)):
        entries = list(manifest)
    else:
        raise ValueError("manifest must be a dict or a list of entries")
    normalized = []
    for e in entries:
        if not isinstance(e, dict) or "path" not in e or "sha256" not in e:
            raise ValueError(f"manifest entry lacks path/sha256: {e!r}")
        normalized.append({"path": str(e["path"]), "sha256": str(e["sha256"]).lower(),
                           **({"size": e["size"]} if "size" in e else {})})
    return normalized, commit


class OriginalCodeAdapter(ABC):
    """Base contract. Subclasses set ``repository`` and ``default_argv``."""

    repository = None          # e.g. "neuralese-sdk"
    default_argv = ["python3", "-m", "pytest", "-q"]

    def __init__(self, snapshot_dir=None, artifact_dir=None, policy=None):
        self.snapshot_dir = Path(snapshot_dir) if snapshot_dir else None
        self.artifact_dir = Path(artifact_dir) if artifact_dir else None
        self.policy = policy
        self._prepared = False
        self._verification = None
        self._created_artifact_dir = False

    # -- lifecycle ---------------------------------------------------------
    def prepare(self, snapshot_dir=None, artifact_dir=None,
                require_read_only=False):
        """Register an existing local snapshot. No network, no writes to it."""
        if snapshot_dir is not None:
            self.snapshot_dir = Path(snapshot_dir)
        if artifact_dir is not None:
            self.artifact_dir = Path(artifact_dir)
        if self.snapshot_dir is None or not self.snapshot_dir.is_dir():
            raise ValueError(f"snapshot_dir does not exist: {self.snapshot_dir}")
        if self.artifact_dir is None:
            self.artifact_dir = self.snapshot_dir.parent / (
                self.snapshot_dir.name + "-artifacts")
        if (self.artifact_dir.resolve() == self.snapshot_dir.resolve()
                or self.snapshot_dir.resolve() in self.artifact_dir.resolve().parents):
            raise ValueError("artifact_dir must not be inside the snapshot "
                             "(source stays read-only)")
        self._created_artifact_dir = not self.artifact_dir.exists()
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        read_only = self._source_is_read_only()
        if require_read_only and not read_only:
            raise PermissionError(
                f"snapshot {self.snapshot_dir} has write permission bits set; "
                "chmod it read-only before use (adapter will not modify it)")
        self._prepared = True
        self._verification = None
        return {"repository": self.repository,
                "snapshot_dir": str(self.snapshot_dir),
                "artifact_dir": str(self.artifact_dir),
                "source_read_only": read_only,
                "network_used": False}

    def _source_is_read_only(self):
        """True iff no write bit is set on the snapshot root or any file/dir
        in it (permission-bit check; never probes by writing)."""
        paths = [self.snapshot_dir, *self.snapshot_dir.rglob("*")]
        return all(not (p.stat().st_mode & 0o222) for p in paths
                   if not (_IGNORED_PARTS & set(p.relative_to(
                       self.snapshot_dir).parts)) or p == self.snapshot_dir)

    # -- verification ------------------------------------------------------
    def verify_source(self, manifest=None, commit_sha=None):
        """Check the snapshot against a SHA-256 manifest; record commit SHA.

        ``manifest`` may be a dict/list (see _normalize_manifest) or None to
        load ``<snapshot>.manifest.json`` beside the snapshot, then
        ``manifest.json`` inside it (excluded from the file comparison).
        Returns a result dict; ``ok`` is True only on an exact match.
        """
        if not self._prepared:
            raise RuntimeError("call prepare() before verify_source()")
        manifest_file = None
        if manifest is None:
            for candidate in (self.snapshot_dir.parent
                              / (self.snapshot_dir.name + ".manifest.json"),
                              self.snapshot_dir / "manifest.json"):
                if candidate.is_file():
                    manifest = json.loads(candidate.read_text())
                    manifest_file = candidate
                    break
            if manifest is None:
                raise ValueError("no manifest supplied and none found beside "
                                 "or inside the snapshot")
        entries, manifest_commit = _normalize_manifest(manifest)
        commit = commit_sha or manifest_commit
        if commit is not None and not _COMMIT_RE.match(str(commit)):
            raise ValueError(f"commit_sha is not a hex SHA: {commit!r}")

        expected = {e["path"]: e for e in entries}
        actual = {}
        for p in _iter_source_files(self.snapshot_dir):
            rel = str(p.relative_to(self.snapshot_dir))
            if manifest_file is not None and p.resolve() == manifest_file.resolve():
                continue
            actual[rel] = p

        mismatches, missing = [], []
        for rel, entry in sorted(expected.items()):
            p = actual.get(rel)
            if p is None:
                missing.append(rel)
                continue
            digest = _sha256_file(p)
            if digest != entry["sha256"]:
                mismatches.append({"path": rel, "expected_sha256": entry["sha256"],
                                   "actual_sha256": digest})
        extra = sorted(set(actual) - set(expected))
        canonical = [{"path": e["path"], "sha256": e["sha256"]}
                     for e in sorted(entries, key=lambda e: e["path"])]
        result = {
            "repository": self.repository,
            "ok": not (mismatches or missing or extra),
            "commit_sha": str(commit) if commit else None,
            "manifest_sha256": hashlib.sha256(
                json.dumps(canonical, sort_keys=True).encode()).hexdigest(),
            "checked_files": len(expected),
            "mismatches": mismatches,
            "missing": missing,
            "extra_unverified_files": extra,
            "source_read_only": self._source_is_read_only(),
        }
        self._verification = result
        return result

    # -- execution ---------------------------------------------------------
    def run(self, argv=None, policy=None):
        """Run in the fail-closed sandbox. NOT_RUN unless the source verified
        OK *and* Docker is available; never executes on the host."""
        if not self._prepared:
            raise RuntimeError("call prepare() before run()")
        argv = list(argv) if argv is not None else list(self.default_argv)
        if not self._verification or not self._verification["ok"]:
            return {"status": "NOT_RUN",
                    "reason": "source not verified against its manifest "
                              "(fail-closed); call verify_source() first",
                    "policy_version": POLICY_VERSION,
                    "image_digest": None, "argv": argv, "returncode": None,
                    "repository": self.repository,
                    "commit_sha": (self._verification or {}).get("commit_sha")}
        result = run_untrusted(argv, self.snapshot_dir, self.artifact_dir,
                               policy=policy if policy is not None else self.policy)
        result["repository"] = self.repository
        result["commit_sha"] = self._verification["commit_sha"]
        result["manifest_sha256"] = self._verification["manifest_sha256"]
        return result

    def collect_artifacts(self):
        """Hash every file the run produced in artifact_dir (read-only op)."""
        artifacts = []
        if self.artifact_dir and self.artifact_dir.is_dir():
            for p in sorted(self.artifact_dir.rglob("*")):
                if p.is_file():
                    artifacts.append({
                        "path": str(p.relative_to(self.artifact_dir)),
                        "size": p.stat().st_size,
                        "sha256": _sha256_file(p),
                    })
        return {"repository": self.repository,
                "artifact_dir": str(self.artifact_dir) if self.artifact_dir else None,
                "artifacts": artifacts,
                "artifact_count": len(artifacts),
                "manifest_sha256": hashlib.sha256(
                    json.dumps(artifacts, sort_keys=True).encode()).hexdigest()}

    def cleanup(self, remove_artifacts=False):
        """Reset adapter state. Removes the artifact dir only on explicit
        request; the snapshot is never touched."""
        removed = False
        if remove_artifacts and self.artifact_dir and self.artifact_dir.is_dir():
            if self.snapshot_dir and (
                    self.artifact_dir.resolve() == self.snapshot_dir.resolve()
                    or self.snapshot_dir.resolve()
                    in self.artifact_dir.resolve().parents):
                raise ValueError("refusing to remove artifacts inside the snapshot")
            shutil.rmtree(self.artifact_dir)
            removed = True
        self._prepared = False
        self._verification = None
        return {"repository": self.repository, "artifacts_removed": removed,
                "source_touched": False}
