"""Experiment / reproduction engine: reruns with fixed seeds, command+hardware+log capture,
resource limits, and result comparison. Untrusted code must run in the Docker sandbox
(see sandbox/); this runner applies rlimits and timeouts as a second layer."""
import hashlib, json, os, platform, resource, subprocess, sys, time
from pathlib import Path

def _limits(cpu_seconds=120, mem_mb=2048):
    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_AS, (mem_mb*1024*1024, mem_mb*1024*1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64*1024*1024,)*2)
    return apply

def run_experiment(command, seed=0, timeout=300, cwd=None, env_extra=None, log_dir=None):
    env = dict(os.environ)
    env.update({"PYTHONHASHSEED": str(seed), "NIRL_SEED": str(seed),
                "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"})
    # never leak credentials into experiment processes
    for k in list(env):
        if any(s in k.upper() for s in ("TOKEN","SECRET","API_KEY","PASSWORD")):
            del env[k]
    if env_extra:
        env.update(env_extra)
    t0 = time.time()
    try:
        proc = subprocess.run(command, shell=isinstance(command, str), cwd=cwd, env=env,
            capture_output=True, text=True, timeout=timeout, preexec_fn=_limits())  # nosec B602 - lab-operator command, rlimits+timeout+credential-filtered env; never user input
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as e:
        rc, out, err = -1, e.stdout or "", f"TIMEOUT after {timeout}s"
    duration = time.time()-t0
    log = {"command": command, "seed": seed, "returncode": rc, "duration_s": duration,
           "stdout_tail": out[-4000:], "stderr_tail": err[-4000:],
           "hardware": {"machine": platform.machine(), "cpu_count": os.cpu_count()},
           "software": {"python": sys.version.split()[0], "platform": platform.platform()}}
    log["log_hash"] = hashlib.sha256(json.dumps(log, sort_keys=True).encode()).hexdigest()
    if log_dir:
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        (Path(log_dir)/f"{log['log_hash'][:16]}.json").write_text(json.dumps(log, indent=2))
    return log

def compare_results(a: dict, b: dict, tol=1e-6):
    diffs = {}
    for k in sorted(set(a) | set(b)):
        va, vb = a.get(k), b.get(k)
        if isinstance(va,(int,float)) and isinstance(vb,(int,float)):
            if abs(va-vb) > tol:
                diffs[k] = {"a": va, "b": vb, "abs_diff": abs(va-vb)}
        elif va != vb:
            diffs[k] = {"a": va, "b": vb}
    return {"match": not diffs, "diffs": diffs, "tolerance": tol}
