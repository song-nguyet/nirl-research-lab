"""NIRL v3: hardened runner, fail-closed sandbox, original-code adapters."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest

from core.adapters import NTPAdapter, UCBAdapter
from core.experiment_runner import sandbox
from core.experiment_runner.runner import run_experiment
from core.experiment_runner.sandbox import (
    POLICY_VERSION, build_docker_command, run_untrusted, sandbox_available,
)

PY = sys.executable


# ---------------------------------------------------------------- runner ---
def test_string_command_rejected_no_shell():
    with pytest.raises(ValueError):
        run_experiment("echo hi; rm -rf /")
    with pytest.raises(ValueError):
        run_experiment([])
    with pytest.raises(ValueError):
        run_experiment([PY, 123])


def test_shell_metacharacters_are_inert_argv(tmp_path):
    marker = tmp_path / "pwned"
    log = run_experiment(
        [PY, "-c", "import sys; print(sys.argv[1:])",
         ";", "rm", "-rf", "/", "&&", f"touch {marker}", "$(touch x)"])
    assert log["returncode"] == 0
    assert "';'" in log["stdout_tail"] and "'rm'" in log["stdout_tail"]
    assert not marker.exists()


def test_executable_allowlist_and_extension():
    with pytest.raises(ValueError):
        run_experiment(["/bin/sh", "-c", "echo hi"])
    with pytest.raises(ValueError):
        run_experiment(["curl", "https://example.invalid"])
    # Explicit per-call extension works.
    log = run_experiment(["echo", "hello"], allowlist=["echo"])
    assert log["returncode"] == 0 and "hello" in log["stdout_tail"]


def test_credential_leakage_via_env_extra_filtered():
    secret = "s3cr3t-value-do-not-leak-123"
    log = run_experiment(
        [PY, "-c", "import os, json; print(json.dumps(sorted(os.environ)))"],
        env_extra={"MY_TOKEN": secret, "API_KEY": secret, "DB_PASSWORD": secret,
                   "SESSION_COOKIE": secret, "SAFE_VAR": "ok"})
    assert log["returncode"] == 0
    keys = json.loads(log["stdout_tail"].strip().splitlines()[-1])
    assert "SAFE_VAR" in keys and "NIRL_SEED" in keys
    for leaked in ("MY_TOKEN", "API_KEY", "DB_PASSWORD", "SESSION_COOKIE"):
        assert leaked not in keys
        assert leaked in log["removed_env_keys"]  # names logged...
    assert secret not in json.dumps(log)          # ...values never logged


def test_parent_env_not_inherited(monkeypatch):
    monkeypatch.setenv("SOME_RANDOM_PARENT_VAR", "1")
    monkeypatch.setenv("PARENT_TOKEN", "x")
    log = run_experiment(
        [PY, "-c", "import os; print(sorted(os.environ))"])
    assert "SOME_RANDOM_PARENT_VAR" not in log["stdout_tail"]
    assert "PARENT_TOKEN" not in log["stdout_tail"]
    assert "PATH" in log["env_keys"]


def test_timeout_kills_whole_process_group(tmp_path):
    marker = tmp_path / "grandchild-ran"
    inner = (f"import time; time.sleep(2); "
             f"open({str(marker)!r}, 'w').write('x')")
    script = (
        "import subprocess, sys, time;"
        f"subprocess.Popen([sys.executable, '-c', {inner!r}]);"
        "time.sleep(30)"
    )
    t0 = time.time()
    log = run_experiment([PY, "-c", script], timeout=1)
    assert log["timed_out"] and log["returncode"] == -1
    assert time.time() - t0 < 8
    time.sleep(2.5)  # grandchild would have written by now if it survived
    assert not marker.exists()


def test_memory_resource_limit_fails():
    log = run_experiment(
        [PY, "-c", "x = bytearray(1024 * 1024 * 1024); print(len(x))"],
        mem_mb=256, timeout=30)
    assert log["returncode"] != 0
    assert "MemoryError" in log["stderr_tail"]


def test_output_is_bounded():
    log = run_experiment(
        [PY, "-c", "print('x' * 300000)"],
        max_output_bytes=10_000, timeout=30)
    assert log["returncode"] == 0
    assert log["stdout_bytes"] > 300_000
    assert log["output_truncated"] is True
    assert len(log["stdout_tail"]) <= 4000


# --------------------------------------------------------------- sandbox ---
def test_sandbox_fail_closed_when_docker_unavailable(tmp_path, monkeypatch):
    src = tmp_path / "src"; src.mkdir()
    (src / "main.py").write_text("open('/artifacts/pwned','w')\n")
    artifacts = tmp_path / "artifacts"
    monkeypatch.setattr(sandbox, "sandbox_status", lambda: {
        "available": False, "docker_cli": None, "server_version": None,
        "reason": "docker CLI not found on PATH"})
    result = run_untrusted(["python3", "main.py"], src, artifacts)
    assert result["status"] == "NOT_RUN"
    assert result["policy_version"] == POLICY_VERSION
    assert result["image_digest"] is None
    assert result["returncode"] is None
    assert "fail-closed" in result["reason"]
    assert not (artifacts / "pwned").exists()  # nothing ran anywhere


def test_sandbox_real_host_state_is_consistent(tmp_path):
    # On this VM Docker is absent -> NOT_RUN. On a Docker host we only assert
    # the status probe agrees with itself (no image pull, no execution here).
    src = tmp_path / "src"; src.mkdir()
    assert isinstance(sandbox_available(), bool)
    if not sandbox_available():
        result = run_untrusted(["python3", "--version"], src, tmp_path / "a")
        assert result["status"] == "NOT_RUN" and result["image_digest"] is None


def test_docker_command_isolation_flags(tmp_path):
    src = tmp_path / "src"; src.mkdir()
    cmd = build_docker_command(["python3", "-m", "pytest"], src, tmp_path / "art")
    joined = " ".join(cmd)
    assert cmd[:3] == ["docker", "run", "--rm"]
    for flag in ("--network none", "--read-only", "--cap-drop ALL",
                 "no-new-privileges:true", "--pids-limit 256",
                 "--memory 2g", "--cpus 2", "--user 65534:65534",
                 "--pull never", "/source:ro", "/artifacts:rw"):
        assert flag in joined, flag
    assert "docker.sock" not in joined
    assert "TOKEN" not in joined and "SECRET" not in joined


def test_sandbox_rejects_unsafe_mounts_and_string_argv(tmp_path):
    src = tmp_path / "src"; src.mkdir()
    with pytest.raises(ValueError):
        run_untrusted("python3 main.py", src, tmp_path / "a")
    with pytest.raises(ValueError):
        run_untrusted(["python3"], src, src / "inside")  # artifacts in source
    with pytest.raises(ValueError):
        run_untrusted(["python3"], "/", tmp_path / "a")


# --------------------------------------------------------------- adapters --
def _make_snapshot(tmp_path, files=None):
    src = tmp_path / "snapshot"; src.mkdir()
    files = files or {"main.py": "print('hi')\n", "pkg/mod.py": "X = 1\n"}
    for rel, content in files.items():
        p = src / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    entries = [{"path": rel, "size": len(c.encode()),
                "sha256": hashlib.sha256(c.encode()).hexdigest()}
               for rel, c in sorted(files.items())]
    manifest = {"entries": entries, "commit_sha": "a" * 40}
    return src, manifest


def test_adapter_verify_ok_and_run_fail_closed(tmp_path, monkeypatch):
    src, manifest = _make_snapshot(tmp_path)
    monkeypatch.setattr(sandbox, "sandbox_status", lambda: {
        "available": False, "docker_cli": None, "server_version": None,
        "reason": "docker CLI not found on PATH"})
    for cls, repo in ((NTPAdapter, "neuralese-sdk"),
                      (UCBAdapter, "universal-cognitive-bus")):
        adapter = cls()
        prep = adapter.prepare(src, tmp_path / f"art-{repo}")
        assert prep["network_used"] is False
        # Unverified source must not run even before Docker is consulted.
        assert adapter.run()["status"] == "NOT_RUN"
        result = adapter.verify_source(manifest)
        assert result["ok"] and result["commit_sha"] == "a" * 40
        assert result["checked_files"] == 2
        run = adapter.run()
        assert run["status"] == "NOT_RUN"          # no Docker -> fail-closed
        assert run["repository"] == repo
        assert run["commit_sha"] == "a" * 40
        assert run["image_digest"] is None
        collected = adapter.collect_artifacts()
        assert collected["artifact_count"] == 0
        assert adapter.cleanup()["source_touched"] is False


def test_adapter_verify_detects_bad_manifest_hash(tmp_path):
    src, manifest = _make_snapshot(tmp_path)
    manifest["entries"][0]["sha256"] = "0" * 64  # wrong hash
    adapter = NTPAdapter()
    adapter.prepare(src, tmp_path / "art")
    result = adapter.verify_source(manifest)
    assert not result["ok"]
    assert len(result["mismatches"]) == 1
    assert result["mismatches"][0]["path"] == "main.py"
    assert adapter.run()["status"] == "NOT_RUN"  # failed verify -> no run


def test_adapter_verify_detects_tampered_and_extra_files(tmp_path):
    src, manifest = _make_snapshot(tmp_path)
    (src / "main.py").write_text("print('tampered')\n")
    (src / "sneaky.py").write_text("import os\n")
    adapter = UCBAdapter()
    adapter.prepare(src, tmp_path / "art")
    result = adapter.verify_source(manifest)
    assert not result["ok"]
    assert [m["path"] for m in result["mismatches"]] == ["main.py"]
    assert result["extra_unverified_files"] == ["sneaky.py"]


def test_adapter_source_read_only_not_modified(tmp_path, monkeypatch):
    src, manifest = _make_snapshot(tmp_path)
    before = {str(p.relative_to(src)): (p.read_bytes(), p.stat().st_mtime_ns)
              for p in src.rglob("*") if p.is_file()}
    for p in sorted(src.rglob("*"), reverse=True):
        p.chmod(0o555 if p.is_dir() else 0o444)
    src.chmod(0o555)
    monkeypatch.setattr(sandbox, "sandbox_status", lambda: {
        "available": False, "docker_cli": None, "server_version": None,
        "reason": "docker CLI not found on PATH"})
    try:
        adapter = NTPAdapter()
        prep = adapter.prepare(src, tmp_path / "art", require_read_only=True)
        assert prep["source_read_only"] is True
        assert adapter.verify_source(manifest)["ok"]
        assert adapter.run()["status"] == "NOT_RUN"
        adapter.collect_artifacts()
        adapter.cleanup(remove_artifacts=True)
        after = {str(p.relative_to(src)): (p.read_bytes(), p.stat().st_mtime_ns)
                 for p in src.rglob("*") if p.is_file()}
        assert after == before  # content and mtimes untouched, no new files
    finally:
        src.chmod(0o755)
        for p in src.rglob("*"):
            p.chmod(0o755 if p.is_dir() else 0o644)
