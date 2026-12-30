"""NIRL v3.1 security lab: enforceable policies, not just documentation.

Covers threat model, least-privilege roles, credential isolation (env
allowlist scrubbing), fail-closed sandbox policy, network/resource/filesystem
policy, dependency + secret scanning interfaces, a deterministic fuzzing
interface, hash-chained audit logging, and backup/recovery with checksums.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import tarfile
import time
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- threat model
THREAT_MODEL = [
    {"id": "T1", "threat": "Untrusted experiment code escapes to host",
     "mitigation": "Fail-closed Docker sandbox; no host fallback (SandboxPolicy)"},
    {"id": "T2", "threat": "Host credentials leak into experiment env/logs",
     "mitigation": "Env allowlist scrubbing + secret scanning of outputs"},
    {"id": "T3", "threat": "Path traversal reads/writes outside workspace",
     "mitigation": "PathGuard.resolve_within rejects escapes incl. symlinks"},
    {"id": "T4", "threat": "Ledger/evidence tampering after the fact",
     "mitigation": "Ed25519 hash chain + signed manifests + external anchor"},
    {"id": "T5", "threat": "Self-certification / undisclosed conflict of interest",
     "mitigation": "cross_lab_reviewer E4 rules + conflict_registry"},
    {"id": "T6", "threat": "Supply-chain: unpinned/vulnerable dependencies",
     "mitigation": "DependencyScanner flags unpinned + known-bad patterns"},
    {"id": "T7", "threat": "Resource exhaustion (CPU/mem/disk/network)",
     "mitigation": "ResourcePolicy limits passed to sandbox; network=none default"},
    {"id": "T8", "threat": "Loss of evidence data",
     "mitigation": "Checksum-verified backup/restore (BackupManager)"},
]

# ------------------------------------------------------------- least privilege
ROLES = {  # role -> allowed actions; deny-by-default
    "public": {"read_public"},
    "reviewer": {"read_public", "submit_review", "submit_reproduction"},
    "researcher": {"read_public", "read_private", "create_experiment", "submit_review"},
    "lab_admin": {"read_public", "read_private", "create_experiment", "submit_review",
                  "manage_projects", "manage_keys"},
}


def authorize(role: str, action: str) -> bool:
    return action in ROLES.get(role, set())


# --------------------------------------------------------- credential isolation
ENV_ALLOWLIST = {"PATH", "LANG", "LC_ALL", "TZ", "HOME", "TMPDIR", "PYTHONHASHSEED"}
_SECRET_NAME = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|AUTH|PRIVATE|SESSION|COOKIE)", re.I)


def scrub_env(env: dict | None = None, extra_allow: set | None = None) -> dict:
    """Return an environment safe to hand to untrusted experiment code.

    Only allowlisted names survive; anything secret-looking is dropped even
    if a caller tries to allowlist it (fail-closed)."""
    env = dict(os.environ if env is None else env)
    allow = ENV_ALLOWLIST | (extra_allow or set())
    return {k: v for k, v in env.items() if k in allow and not _SECRET_NAME.search(k)}


def assert_no_credential_leak(env: dict, secret_values: list[str]) -> None:
    for name, value in env.items():
        if _SECRET_NAME.search(name):
            raise PermissionError(f"secret-looking env var present: {name}")
        for secret in secret_values:
            if secret and secret in str(value):
                raise PermissionError(f"credential value leaked via env var {name}")


# ------------------------------------------------------------------ path guard
class PathTraversalError(PermissionError):
    pass


class PathGuard:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def resolve_within(self, candidate: str | Path) -> Path:
        p = Path(candidate)
        resolved = (p if p.is_absolute() else self.root / p).resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise PathTraversalError(f"path escapes workspace root: {candidate}")
        return resolved


# --------------------------------------------------------------- sandbox policy
@dataclass
class NetworkPolicy:
    mode: str = "none"  # none | allowlist
    allow_hosts: tuple = ()

    def validate(self):
        if self.mode not in ("none", "allowlist"):
            raise ValueError(f"unknown network mode {self.mode}")
        if self.mode == "none" and self.allow_hosts:
            raise ValueError("network=none cannot carry allow_hosts")


@dataclass
class ResourcePolicy:
    cpus: float = 2.0
    memory_mb: int = 2048
    pids_limit: int = 256
    timeout_s: int = 600
    disk_mb: int = 1024

    def validate(self):
        if not (0 < self.cpus <= 16 and 64 <= self.memory_mb <= 65536
                and 1 <= self.pids_limit <= 4096 and 1 <= self.timeout_s <= 86400):
            raise ValueError("resource policy out of bounds")


@dataclass
class FilesystemPolicy:
    read_only_root: bool = True
    writable_tmp_mb: int = 256
    forbidden_mounts: tuple = ("/", "/etc", "/root", "/home", "/var/run", "/run",
                               "/var/run/docker.sock")

    def check_mount(self, path: str) -> None:
        if str(Path(path)) in self.forbidden_mounts:
            raise PermissionError(f"forbidden mount: {path}")


@dataclass
class SandboxPolicy:
    """Fail-closed: untrusted code runs only if a real sandbox is available."""
    network: NetworkPolicy = field(default_factory=NetworkPolicy)
    resources: ResourcePolicy = field(default_factory=ResourcePolicy)
    filesystem: FilesystemPolicy = field(default_factory=FilesystemPolicy)
    require_docker: bool = True

    def docker_available(self) -> tuple[bool, str]:
        try:  # reuse v3.0 sandbox probe when importable
            from core.experiment_runner.sandbox import sandbox_status
            st = sandbox_status()
            return bool(st["available"]), st["reason"]
        except Exception:
            cli = shutil.which("docker")
            return (cli is not None), ("docker CLI present" if cli else "docker CLI not found")

    def check_can_run_untrusted(self) -> dict:
        self.network.validate(); self.resources.validate()
        available, reason = self.docker_available()
        if self.require_docker and not available:
            return {"decision": "NOT_RUN", "fail_closed": True,
                    "reason": f"sandbox unavailable, refusing host fallback: {reason}"}
        return {"decision": "RUN_SANDBOXED" if available else "RUN_HOST_TRUSTED_ONLY",
                "fail_closed": self.require_docker, "reason": reason}


# ------------------------------------------------------------------- scanning
_SECRET_PATTERNS = [
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("generic_assignment", re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]")),
    ("bearer", re.compile(r"Bearer\s+[A-Za-z0-9._\-]{20,}")),
]


def scan_secrets(text: str) -> list[dict]:
    """Return findings with kind+offset only — never the secret value itself."""
    findings = []
    for kind, pat in _SECRET_PATTERNS:
        for m in pat.finditer(text or ""):
            findings.append({"kind": kind, "offset": m.start()})
    return findings


def redact_secrets(text: str) -> str:
    out = text or ""
    for _kind, pat in _SECRET_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


class DependencyScanner:
    """Interface + offline checks. Online CVE lookup is pluggable, not faked."""

    def __init__(self, cve_lookup=None):
        self.cve_lookup = cve_lookup  # callable(name, version) -> list[str]

    def scan_requirements(self, text: str) -> list[dict]:
        findings = []
        for line in (text or "").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name = re.split(r"[<>=!~\[]", line)[0].strip()
            if "==" not in line:
                findings.append({"package": name, "issue": "unpinned_version", "line": line})
            else:
                version = line.split("==", 1)[1].split(";")[0].strip()
                if self.cve_lookup:
                    for cve in self.cve_lookup(name, version):
                        findings.append({"package": name, "issue": "known_cve", "cve": cve})
            if "http://" in line:  # direct URL / VCS over plain HTTP
                findings.append({"package": name, "issue": "insecure_source", "line": line})
        return findings


# -------------------------------------------------------------------- fuzzing
def fuzz_callable(fn, seeds: list[bytes], iterations: int = 200, rng_seed: int = 0) -> dict:
    """Deterministic mutation fuzzing interface: crashes are recorded, not hidden."""
    rng = random.Random(rng_seed)
    crashes = []
    for i in range(iterations):
        data = bytearray(rng.choice(seeds) if seeds else b"")
        for _ in range(rng.randint(1, 4)):
            if data and rng.random() < 0.7:
                data[rng.randrange(len(data))] = rng.randrange(256)
            else:
                data.append(rng.randrange(256))
        try:
            fn(bytes(data))
        except Exception as exc:  # a crash is a finding
            crashes.append({"iteration": i, "input_hex": bytes(data).hex(),
                            "error": f"{type(exc).__name__}: {exc}"})
    return {"iterations": iterations, "crashes": crashes, "ok": not crashes}


# ----------------------------------------------------------------- audit log
class AuditLog:
    """Append-only hash-chained audit log (JSONL)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _head(self) -> str:
        if not self.path.exists():
            return "0" * 64
        lines = [l for l in self.path.read_text().splitlines() if l.strip()]
        return json.loads(lines[-1])["entry_hash"] if lines else "0" * 64

    def append(self, actor: str, action: str, detail: dict | None = None) -> dict:
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "actor": actor, "action": action,
                 "detail": json.loads(redact_secrets(json.dumps(detail or {}))),
                 "prev_hash": self._head()}
        entry["entry_hash"] = hashlib.sha256(
            json.dumps(entry, sort_keys=True).encode()).hexdigest()
        with self.path.open("a") as fh:
            fh.write(json.dumps(entry) + "\n")
        return entry

    def verify(self) -> dict:
        prev, n = "0" * 64, 0
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                if not line.strip():
                    continue
                e = json.loads(line); n += 1
                body = {k: v for k, v in e.items() if k != "entry_hash"}
                if e["prev_hash"] != prev or hashlib.sha256(
                        json.dumps(body, sort_keys=True).encode()).hexdigest() != e["entry_hash"]:
                    return {"valid": False, "entries": n, "failed_at": n}
                prev = e["entry_hash"]
        return {"valid": True, "entries": n}


# ------------------------------------------------------------- backup/recovery
class BackupManager:
    def backup(self, source_dir: str | Path, archive: str | Path) -> dict:
        source, archive = Path(source_dir), Path(archive)
        archive.parent.mkdir(parents=True, exist_ok=True)
        manifest = {}
        with tarfile.open(archive, "w:gz") as tar:
            for p in sorted(source.rglob("*")):
                if p.is_file() and not p.is_symlink():
                    rel = str(p.relative_to(source))
                    manifest[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
                    tar.add(p, arcname=rel)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        sidecar = {"archive_sha256": digest, "files": manifest,
                   "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        Path(str(archive) + ".manifest.json").write_text(json.dumps(sidecar, indent=2))
        return sidecar

    def restore(self, archive: str | Path, dest: str | Path) -> dict:
        archive, dest = Path(archive), Path(dest)
        sidecar = json.loads(Path(str(archive) + ".manifest.json").read_text())
        if hashlib.sha256(archive.read_bytes()).hexdigest() != sidecar["archive_sha256"]:
            raise ValueError("archive checksum mismatch — refusing restore")
        dest.mkdir(parents=True, exist_ok=True)
        guard = PathGuard(dest)
        with tarfile.open(archive) as tar:
            for member in tar.getmembers():
                guard.resolve_within(member.name)  # zip-slip / tar-slip guard
            tar.extractall(dest, filter="data")
        bad = [rel for rel, h in sidecar["files"].items()
               if hashlib.sha256((dest / rel).read_bytes()).hexdigest() != h]
        if bad:
            raise ValueError(f"restored files failed checksum: {bad}")
        return {"restored_files": len(sidecar["files"]), "verified": True}
