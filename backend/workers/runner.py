"""Background experiment worker: thread + timeout + cooperative cancel.

The workload is a deterministic synthetic computation (SHA-256 chain over
the experiment config + seed) — it never executes arbitrary user code or
shell commands. `config.duration_seconds` (capped by timeout) simulates
long-running work so cancel/timeout paths are real and testable.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time


from ..database.models import EvidenceRecord, Experiment, ExperimentRun, utcnow

_registry: dict[int, tuple[threading.Thread, threading.Event]] = {}
_lock = threading.Lock()


def is_running(experiment_id: int) -> bool:
    with _lock:
        entry = _registry.get(experiment_id)
        return bool(entry and entry[0].is_alive())


def cancel(experiment_id: int) -> bool:
    with _lock:
        entry = _registry.get(experiment_id)
    if entry and entry[0].is_alive():
        entry[1].set()
        return True
    return False


def _workload(exp: Experiment, cancel_event: threading.Event,
              deadline: float) -> tuple[str, dict]:
    config = exp.config_json or {}
    duration = float(config.get("duration_seconds", 0.05))
    duration = max(0.0, min(duration, 3600.0))
    seed_material = json.dumps(
        {"name": exp.name, "config": config, "seed": exp.random_seed},
        sort_keys=True, default=str).encode()
    digest = hashlib.sha256(seed_material).hexdigest()
    started = time.monotonic()
    iterations = 0
    while time.monotonic() - started < duration:
        if cancel_event.is_set():
            return "cancelled", {"iterations": iterations, "digest": digest}
        if time.monotonic() > deadline:
            return "timeout", {"iterations": iterations, "digest": digest}
        digest = hashlib.sha256(digest.encode()).hexdigest()
        iterations += 1
        time.sleep(0.01)
    return "completed", {"iterations": iterations, "digest": digest,
                         "duration_seconds": round(time.monotonic() - started, 4)}


def _run(session_factory, experiment_id: int, cancel_event: threading.Event) -> None:
    with session_factory() as session:
        exp = session.get(Experiment, experiment_id)
        if exp is None:
            return
        exp.status = "running"
        exp.started_at = utcnow()
        exp.error = None
        run = ExperimentRun(experiment_id=exp.id, status="running",
                            worker_id=threading.current_thread().name,
                            started_at=utcnow())
        session.add(run)
        session.commit()
        run_id, timeout = run.id, float(exp.timeout_seconds or 60.0)
        # Detach plain values needed by the workload.
        snapshot = Experiment(name=exp.name, config_json=exp.config_json,
                              random_seed=exp.random_seed)

    deadline = time.monotonic() + timeout
    try:
        status, result = _workload(snapshot, cancel_event, deadline)
        error = None
    except Exception as exc:  # pragma: no cover - defensive
        status, result, error = "failed", {}, f"{type(exc).__name__}: {exc}"

    with session_factory() as session:
        exp = session.get(Experiment, experiment_id)
        run = session.get(ExperimentRun, run_id)
        if exp is not None:
            exp.status = status
            exp.result_json = result
            exp.error = error or ("timed out" if status == "timeout" else None)
            exp.finished_at = utcnow()
            if status == "completed":
                session.add(EvidenceRecord(
                    experiment_external_id=exp.external_id, experiment_id=exp.id,
                    claim_ref=None, status="PASS", evidence_level="E1",
                    command=exp.command, raw_result_json=result,
                    record_hash=hashlib.sha256(json.dumps(
                        {"exp": exp.external_id, "result": result},
                        sort_keys=True).encode()).hexdigest(),
                    recorded_at=utcnow()))
        if run is not None:
            run.status = status
            run.result_json = result
            run.finished_at = utcnow()
            run.log = f"worker finished with status={status}"
        session.commit()
    with _lock:
        _registry.pop(experiment_id, None)


def start(session_factory, experiment_id: int) -> threading.Thread:
    cancel_event = threading.Event()
    thread = threading.Thread(
        target=_run, args=(session_factory, experiment_id, cancel_event),
        name=f"nirl-worker-{experiment_id}", daemon=True)
    with _lock:
        _registry[experiment_id] = (thread, cancel_event)
    thread.start()
    return thread


def wait(experiment_id: int, timeout: float = 10.0) -> bool:
    """Test/helper: join the worker thread. Returns True if finished."""
    with _lock:
        entry = _registry.get(experiment_id)
    if entry is None:
        return True
    entry[0].join(timeout)
    return not entry[0].is_alive()
