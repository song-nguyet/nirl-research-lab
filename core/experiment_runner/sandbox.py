"""Fail-closed Docker sandbox for untrusted code (NIRL v3).

Policy: untrusted code runs ONLY inside a disposable Docker container with
no network, a read-only rootfs and source mount, a non-root user, dropped
capabilities, ``no-new-privileges`` and CPU/memory/pids limits. The Docker
socket and host credentials are never mounted.

Fail-closed means: if the Docker CLI or daemon is unavailable (as on the
current lab VM), or the pinned image is not already present locally,
``run_untrusted`` does NOT fall back to running on the host. It returns
``status="NOT_RUN"`` with the reason, so evidence records can never claim a
sandboxed run that did not happen. See ``sandbox/README.md``.
"""
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

POLICY_VERSION = "nirl-sandbox-policy/3.0.0"

DEFAULT_POLICY = {
    # Pin by digest in real deployments: "python:3.12-slim@sha256:<digest>".
    # An unpinned tag is accepted only if already present locally; this module
    # never pulls (no implicit network fetch of unpinned code).
    "image": "python:3.12-slim",
    "memory": "2g",
    "cpus": "2",
    "pids_limit": 256,
    "user": "65534:65534",  # nobody:nogroup
    "timeout_s": 600,
    "tmpfs_size": "256m",
}

_FORBIDDEN_MOUNT_ROOTS = {"/", "/etc", "/root", "/home", "/var/run", "/run"}


def sandbox_status():
    """Return {'available': bool, 'reason': str, 'docker_cli': str|None,
    'server_version': str|None}. Never raises."""
    cli = shutil.which("docker")
    if not cli:
        return {"available": False, "docker_cli": None, "server_version": None,
                "reason": "docker CLI not found on PATH"}
    try:
        proc = subprocess.run(  # nosec B603 - fixed argv, no shell
            [cli, "info", "--format", "{{.ServerVersion}}"],
            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"available": False, "docker_cli": cli, "server_version": None,
                "reason": f"docker daemon check failed: {type(e).__name__}: {e}"}
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        return {"available": False, "docker_cli": cli, "server_version": None,
                "reason": "docker daemon unreachable: "
                          + (detail[0] if detail else f"exit {proc.returncode}")}
    return {"available": True, "docker_cli": cli,
            "server_version": proc.stdout.strip(), "reason": "docker daemon reachable"}


def sandbox_available():
    """True only if Docker CLI and daemon both respond. Bool on purpose:
    ``if sandbox_available():`` must never be truthy-by-accident."""
    return sandbox_status()["available"]


def _merged_policy(policy):
    merged = dict(DEFAULT_POLICY)
    if policy:
        merged.update(policy)
    return merged


def _validate_argv(argv):
    if isinstance(argv, (str, bytes)):
        raise ValueError("argv must be a list, not a string; shell execution is banned")
    if not isinstance(argv, (list, tuple)) or not argv:
        raise ValueError("argv must be a non-empty list")
    argv = list(argv)
    if not all(isinstance(a, str) for a in argv):
        raise ValueError("every argv element must be a string")
    return argv


def _validate_dirs(source_dir, artifact_dir):
    source = Path(source_dir).resolve()
    artifacts = Path(artifact_dir).resolve()
    if not source.is_dir():
        raise ValueError(f"source_dir does not exist or is not a directory: {source}")
    if str(source) in _FORBIDDEN_MOUNT_ROOTS or source == Path.home().resolve():
        raise ValueError(f"refusing to mount sensitive host path as source: {source}")
    if (source / "docker.sock").exists() or str(source).endswith("docker.sock"):
        raise ValueError("refusing to mount a directory containing the docker socket")
    if artifacts == source or source in artifacts.parents:
        raise ValueError("artifact_dir must not be the source dir or inside it "
                         "(artifacts are mounted read-write; source must stay read-only)")
    artifacts.mkdir(parents=True, exist_ok=True)
    return source, artifacts


def build_docker_command(argv, source_dir, artifact_dir, policy=None, docker_cli="docker"):
    """Build the exact ``docker run`` argv. Pure: executes nothing, so the
    isolation flags are unit-testable on hosts without Docker."""
    argv = _validate_argv(argv)
    pol = _merged_policy(policy)
    source, artifacts = _validate_dirs(source_dir, artifact_dir)
    return [
        docker_cli, "run", "--rm",
        "--pull", "never",
        "--network", "none",
        "--read-only",
        "--tmpfs", f"/tmp:rw,noexec,nosuid,size={pol['tmpfs_size']}",
        "-v", f"{source}:/source:ro",
        "-v", f"{artifacts}:/artifacts:rw",
        "-w", "/source",
        "--user", str(pol["user"]),
        "--memory", str(pol["memory"]),
        "--memory-swap", str(pol["memory"]),  # no swap beyond the memory cap
        "--cpus", str(pol["cpus"]),
        "--pids-limit", str(pol["pids_limit"]),
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true",
        # Minimal in-container env; no host credential is ever passed through.
        "-e", "HOME=/tmp", "-e", "TMPDIR=/tmp",
        "-e", "PYTHONHASHSEED=0", "-e", "PYTHONDONTWRITEBYTECODE=1",
        str(pol["image"]),
        *argv,
    ]


def _image_digest(cli, image):
    """Digest of a locally present image, or None. Never pulls."""
    if "@sha256:" in image:
        return image.split("@", 1)[1]
    try:
        proc = subprocess.run(  # nosec B603 - fixed argv, no shell
            [cli, "image", "inspect", "--format",
             "{{if .RepoDigests}}{{index .RepoDigests 0}}{{end}}", image],
            capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    out = proc.stdout.strip()
    return out.split("@", 1)[1] if "@sha256:" in out else (out or None)


def _not_run(argv, reason, policy):
    return {
        "status": "NOT_RUN",
        "reason": reason,
        "policy_version": POLICY_VERSION,
        "image": policy["image"],
        "image_digest": None,
        "argv": argv,
        "returncode": None,
        "duration_s": 0.0,
        "stdout_tail": "",
        "stderr_tail": "",
    }


def run_untrusted(argv, source_dir, artifact_dir, policy=None):
    """Run untrusted argv in the Docker sandbox, or not at all.

    Returns a dict with status "RAN" (container executed; check returncode)
    or "NOT_RUN" (fail-closed: nothing was executed on the host either).
    Raises ValueError only for malformed argv / unsafe mount requests.
    """
    argv = _validate_argv(argv)
    pol = _merged_policy(policy)
    # Validate mounts before the availability check so unsafe requests are
    # rejected loudly instead of being masked by a NOT_RUN.
    source, artifacts = _validate_dirs(source_dir, artifact_dir)

    status = sandbox_status()
    if not status["available"]:
        return _not_run(argv, f"sandbox unavailable (fail-closed, not run on host): "
                              f"{status['reason']}", pol)
    digest = _image_digest(status["docker_cli"], pol["image"])
    if digest is None:
        return _not_run(argv, f"image {pol['image']!r} not present locally and "
                              "pulling is disabled (fail-closed)", pol)

    cmd = build_docker_command(argv, source, artifacts, pol,
                               docker_cli=status["docker_cli"])
    t0 = time.time()
    proc = subprocess.Popen(  # nosec B603 - argv built above, no shell
        cmd, shell=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, stdin=subprocess.DEVNULL, start_new_session=True)
    timed_out = False
    try:
        out, err = proc.communicate(timeout=pol["timeout_s"])
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        rc = -1
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except (ProcessLookupError, PermissionError):
                break
            try:
                out, err = proc.communicate(timeout=5)
                break
            except subprocess.TimeoutExpired:
                continue
        else:
            out, err = proc.communicate()
    return {
        "status": "RAN",
        "reason": "executed in docker sandbox" + ("; timed out, killed" if timed_out else ""),
        "policy_version": POLICY_VERSION,
        "image": pol["image"],
        "image_digest": digest,
        "argv": argv,
        "docker_command": cmd,
        "returncode": rc,
        "timed_out": timed_out,
        "duration_s": time.time() - t0,
        "stdout_tail": (out or "")[-4000:],
        "stderr_tail": (err or "")[-4000:],
    }
