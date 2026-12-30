"""Experiment / reproduction engine (NIRL v3, hardened).

Runs *trusted, lab-operator* commands with fixed seeds, rlimits, timeouts and
a credential-free minimal environment. This is NOT a sandbox for untrusted
code: untrusted repositories must go through the fail-closed Docker sandbox
in ``core.experiment_runner.sandbox`` (see ``sandbox/README.md``). The
rlimits/timeout here are a second layer, not isolation.

Hardening relative to v2:
- ``shell=True`` is banned: a string command raises ``ValueError``; commands
  are argv arrays only, so shell metacharacters are inert arguments.
- Executable allowlist (basename, or exactly ``sys.executable``), extendable
  per call via ``allowlist=``.
- Minimal environment allowlist instead of inheriting ``os.environ``.
- Credential filtering happens AFTER all merges, so ``env_extra`` cannot
  re-inject a token. Removed key *names* (never values) are logged.
- rlimits: CPU, address space, file size, open files, process count.
- Timeout kills the whole process group (``start_new_session`` + ``killpg``),
  so grandchildren cannot outlive the run.
- Output is spooled to temp files (bounded by RLIMIT_FSIZE) and only a
  bounded tail is kept in the log.
"""
import hashlib
import json
import os
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DEFAULT_ALLOWLIST = frozenset({"python3", "python", "pytest", "git", "node"})

# Only these variables are inherited from the parent environment.
ENV_ALLOWLIST = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR")

# Any env key containing one of these substrings (case-insensitive) is a
# credential and is stripped after every merge. "KEY" also covers API_KEY.
CREDENTIAL_SUBSTRINGS = (
    "TOKEN", "SECRET", "API_KEY", "PASSWORD", "KEY",
    "CREDENTIAL", "AUTH", "COOKIE", "SESSION",
)

_DEFAULT_PATH = "/usr/local/bin:/usr/bin:/bin"


def _is_credential_key(key):
    upper = key.upper()
    return any(s in upper for s in CREDENTIAL_SUBSTRINGS)


def _validate_command(command, allowlist):
    if isinstance(command, (str, bytes)):
        raise ValueError(
            "command must be an argv list, not a string; shell execution is banned"
        )
    if not isinstance(command, (list, tuple)) or not command:
        raise ValueError("command must be a non-empty argv list")
    argv = list(command)
    if not all(isinstance(a, str) for a in argv):
        raise ValueError("every argv element must be a string")
    allowed = set(DEFAULT_ALLOWLIST)
    if allowlist:
        allowed.update(allowlist)
    exe = argv[0]
    if exe != sys.executable and os.path.basename(exe) not in allowed:
        raise ValueError(
            f"executable {exe!r} is not in the allowlist {sorted(allowed)}; "
            "pass allowlist=[...] to extend it explicitly"
        )
    return argv


def _build_env(seed, env_extra):
    """Minimal env + env_extra, credential-filtered LAST. Returns (env, removed)."""
    env = {k: os.environ[k] for k in ENV_ALLOWLIST if k in os.environ}
    env.setdefault("PATH", _DEFAULT_PATH)
    env.setdefault("LANG", "C.UTF-8")
    if env_extra:
        for k, v in env_extra.items():
            env[str(k)] = str(v)
    # Seed/reproducibility variables are forced after env_extra so a caller
    # cannot silently change the seed the log claims was used.
    env.update({
        "PYTHONHASHSEED": str(seed),
        "NIRL_SEED": str(seed),
        "OMP_NUM_THREADS": "2",
        "MKL_NUM_THREADS": "2",
    })
    removed = sorted(k for k in env if _is_credential_key(k))
    for k in removed:
        del env[k]
    return env, removed


def _limits(cpu_seconds, mem_mb, fsize_mb, nofile, nproc):
    def apply():
        def _set(res, value):
            # Never raise the hard limit; ignore failures (e.g. RLIMIT_NPROC
            # semantics vary) rather than failing the whole run.
            try:
                _soft, hard = resource.getrlimit(res)
                cap = value if hard == resource.RLIM_INFINITY else min(value, hard)
                resource.setrlimit(res, (cap, cap))
            except (ValueError, OSError):
                pass

        _set(resource.RLIMIT_CPU, int(cpu_seconds))
        _set(resource.RLIMIT_AS, int(mem_mb) * 1024 * 1024)
        _set(resource.RLIMIT_FSIZE, int(fsize_mb) * 1024 * 1024)
        _set(resource.RLIMIT_NOFILE, int(nofile))
        # RLIMIT_NPROC counts processes per real UID on Linux, not per
        # process tree. A small value would break legitimate runs on a busy
        # host (child could not fork at all), so use a generous ceiling that
        # still bounds a fork bomb, and ignore failure.
        if hasattr(resource, "RLIMIT_NPROC"):
            _set(resource.RLIMIT_NPROC, int(nproc))

    return apply


def _read_tail(fh, max_bytes):
    fh.seek(0, os.SEEK_END)
    total = fh.tell()
    fh.seek(max(0, total - max_bytes))
    data = fh.read(max_bytes)
    return data.decode("utf-8", errors="replace"), total, total > max_bytes


def run_experiment(command, seed=0, timeout=300, cwd=None, env_extra=None,
                   log_dir=None, allowlist=None, cpu_seconds=120, mem_mb=2048,
                   max_output_bytes=1_000_000):
    """Run an allowlisted argv command; return the experiment log dict.

    Raises ValueError for a string command or a non-allowlisted executable.
    """
    argv = _validate_command(command, allowlist)
    env, removed_env_keys = _build_env(seed, env_extra)
    t0 = time.time()
    timed_out = False
    with tempfile.TemporaryFile() as out_fh, tempfile.TemporaryFile() as err_fh:
        proc = subprocess.Popen(  # nosec B603 - argv only, allowlisted exe, no shell
            argv, shell=False, cwd=cwd, env=env,
            stdout=out_fh, stderr=err_fh, stdin=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=_limits(cpu_seconds, mem_mb, fsize_mb=64,
                               nofile=256, nproc=1024),
        )
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = -1
            # Kill the whole process group so grandchildren die too.
            for sig, grace in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 2.0)):
                try:
                    os.killpg(proc.pid, sig)
                except (ProcessLookupError, PermissionError):
                    break
                try:
                    proc.wait(timeout=grace)
                    break
                except subprocess.TimeoutExpired:
                    continue
            else:
                proc.wait()
        out, out_bytes, out_trunc = _read_tail(out_fh, max_output_bytes)
        err, err_bytes, err_trunc = _read_tail(err_fh, max_output_bytes)
    if timed_out:
        err = (err + f"\nTIMEOUT after {timeout}s (process group killed)").strip()
    duration = time.time() - t0
    log = {
        "command": argv, "seed": seed, "returncode": rc,
        "duration_s": duration, "timed_out": timed_out,
        "stdout_tail": out[-4000:], "stderr_tail": err[-4000:],
        "stdout_bytes": out_bytes, "stderr_bytes": err_bytes,
        "output_truncated": bool(out_trunc or err_trunc),
        # Names only, never values: what the credential filter stripped.
        "removed_env_keys": removed_env_keys,
        "env_keys": sorted(env),
        "limits": {"cpu_seconds": cpu_seconds, "mem_mb": mem_mb,
                   "timeout_s": timeout, "max_output_bytes": max_output_bytes},
        "hardware": {"machine": platform.machine(), "cpu_count": os.cpu_count()},
        "software": {"python": sys.version.split()[0],
                     "platform": platform.platform()},
    }
    log["log_hash"] = hashlib.sha256(
        json.dumps(log, sort_keys=True).encode()).hexdigest()
    if log_dir:
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        (Path(log_dir) / f"{log['log_hash'][:16]}.json").write_text(
            json.dumps(log, indent=2))
    return log


def compare_results(a: dict, b: dict, tol=1e-6):
    diffs = {}
    for k in sorted(set(a) | set(b)):
        va, vb = a.get(k), b.get(k)
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(va - vb) > tol:
                diffs[k] = {"a": va, "b": vb, "abs_diff": abs(va - vb)}
        elif va != vb:
            diffs[k] = {"a": va, "b": vb}
    return {"match": not diffs, "diffs": diffs, "tolerance": tol}
