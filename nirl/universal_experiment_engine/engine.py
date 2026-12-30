"""Universal Experiment Engine (NIRL v3.1): 12 components.

Experiment Registry · Scheduler · Execution Controller · Environment Manager ·
Dataset Loader · Model Loader · Benchmark Runner · Metrics Collector ·
Statistical Analyzer · Result Validator · Evidence Generator ·
Reproduction Packager.

Experiment records carry the full spec field set (aligned with
``nirl/schemas/experiment.schema.json`` and the v3 evidence-ledger record):
experiment_id, claim_id, target_id, protocol, environment, seeds, status,
started_at/finished_at, acceptance_criteria, metrics, baselines,
raw_results_reference, sandbox — plus repository/commit/source/dataset/model
hashes, command, params, evidence_level, reviewer, limitations, hardware,
software_versions and a reproduction manifest (hashes + seed + env + params).
Credential-like keys are redacted from records; values are never stored.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from nirl.distributed_lab.lab import experiment_id_for

STATUSES = ("PASS", "FAIL", "INCONCLUSIVE", "NOT_RUN", "RUNNING", "QUEUED")
EVIDENCE_LEVELS = ("E0", "E1", "E2", "E3", "E4")
REQUIRED_RECORD_FIELDS = (
    "experiment_id", "claim_id", "target_id", "protocol", "environment",
    "seeds", "status", "started_at", "raw_results_reference",
    "repository", "commit_sha", "source_hash", "dataset_hash", "model_hash",
    "command", "params", "evidence_level", "reviewer", "limitations",
    "hardware", "software_versions", "manifest",
)
_CREDENTIAL_KEY = re.compile(r"(token|secret|password|api[_-]?key|credential|"
                             r"auth|cookie|session)", re.I)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def canonical_hash(obj) -> str:
    return hashlib.sha256(json.dumps(
        obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def redact(obj):
    """Deep-copy with credential-like values replaced; keys kept for audit."""
    if isinstance(obj, dict):
        return {k: ("[REDACTED]" if _CREDENTIAL_KEY.search(str(k)) else redact(v))
                for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact(v) for v in obj]
    return obj


# --- 4. Environment Manager -------------------------------------------------
class EnvironmentManager:
    @staticmethod
    def capture() -> dict:
        versions = {"python": platform.python_version()}
        for pkg in ("numpy", "scipy"):
            try:
                versions[pkg] = __import__(pkg).__version__
            except Exception:  # noqa: BLE001 - record absence honestly
                versions[pkg] = None
        return {
            "platform": platform.platform(), "machine": platform.machine(),
            "cpu_count": os.cpu_count(), "python": sys.version.split()[0],
            "software_versions": versions,
            "env_keys_present": sorted(k for k in os.environ
                                       if not _CREDENTIAL_KEY.search(k)),
        }


# --- 1. Experiment Registry -------------------------------------------------
class ExperimentRegistry:
    def __init__(self):
        self._records: dict[str, dict] = {}

    def register(self, record: dict) -> dict:
        errors = validate_record(record)
        if errors:
            raise ValueError(f"invalid experiment record: {errors}")
        self._records[record["experiment_id"]] = redact(record)
        return self._records[record["experiment_id"]]

    def get(self, experiment_id: str) -> dict | None:
        return self._records.get(experiment_id)

    def list(self, status: str | None = None) -> list[dict]:
        return [r for r in self._records.values()
                if status is None or r["status"] == status]


# --- 2. Scheduler -----------------------------------------------------------
class Scheduler:
    """FIFO queue with priority; deterministic ordering (priority, sequence)."""

    def __init__(self):
        self._queue: list[tuple[int, int, dict]] = []
        self._seq = 0

    def submit(self, spec: dict, priority: int = 0) -> str:
        self._queue.append((priority, self._seq, spec))
        self._seq += 1
        return spec["experiment_id"]

    def next(self) -> dict | None:
        if not self._queue:
            return None
        self._queue.sort(key=lambda item: (item[0], item[1]))
        return self._queue.pop(0)[2]

    def pending(self) -> int:
        return len(self._queue)


# --- 5/6. Dataset Loader / Model Loader ------------------------------------
class DatasetLoader:
    @staticmethod
    def load_npz(path) -> dict:
        import numpy as np

        from nirl.dataset_provenance.provenance import sha256_file
        with np.load(path, allow_pickle=False) as data:
            arrays = {k: data[k] for k in data.files}
        return {"path": str(path), "sha256": sha256_file(path), "arrays": arrays,
                "shapes": {k: list(v.shape) for k, v in arrays.items()}}


class ModelLoader:
    @staticmethod
    def describe(path) -> dict:
        from nirl.dataset_provenance.provenance import sha256_file
        p = Path(path)
        if not p.exists():
            return {"path": str(p), "status": "NOT_RUN",
                    "reason": "model file not present"}
        return {"path": str(p), "status": "PRESENT",
                "size_bytes": p.stat().st_size, "sha256": sha256_file(p)}


# --- 8. Metrics Collector / 9. Statistical Analyzer -------------------------
class MetricsCollector:
    def __init__(self):
        self._series: dict[str, list[float]] = {}

    def record(self, name: str, value: float) -> None:
        self._series.setdefault(name, []).append(float(value))

    def series(self) -> dict[str, list[float]]:
        return dict(self._series)


class StatisticalAnalyzer:
    @staticmethod
    def summarise(values) -> dict:
        vals = [float(v) for v in values]
        n = len(vals)
        if n == 0:
            return {"n": 0}
        mean = statistics.fmean(vals)
        sd = statistics.stdev(vals) if n > 1 else 0.0
        half = 1.959964 * sd / math.sqrt(n) if n > 1 else 0.0
        return {"n": n, "mean": mean, "stdev": sd,
                "ci95": [mean - half, mean + half],
                "min": min(vals), "max": max(vals)}


# --- 10. Result Validator ---------------------------------------------------
def validate_record(record: dict) -> list[str]:
    errors = [f"missing field: {f}" for f in REQUIRED_RECORD_FIELDS
              if f not in record]
    if record.get("status") not in STATUSES:
        errors.append(f"invalid status: {record.get('status')!r}")
    if record.get("evidence_level") not in EVIDENCE_LEVELS:
        errors.append(f"invalid evidence_level: {record.get('evidence_level')!r}")
    if not isinstance(record.get("seeds"), list) or not record.get("seeds"):
        errors.append("seeds must be a non-empty list")
    manifest = record.get("manifest") or {}
    for key in ("manifest_hash", "seed", "environment", "params"):
        if key not in manifest:
            errors.append(f"manifest missing: {key}")
    if manifest.get("manifest_hash"):
        body = {k: v for k, v in manifest.items() if k != "manifest_hash"}
        if canonical_hash(body) != manifest["manifest_hash"]:
            errors.append("manifest_hash mismatch (tampered or stale)")
    return errors


class ResultValidator:
    @staticmethod
    def validate(record: dict) -> dict:
        errors = validate_record(record)
        return {"valid": not errors, "errors": errors}


# --- 11. Evidence Generator / 12. Reproduction Packager ---------------------
class EvidenceGenerator:
    """Builds a ledger-ready evidence record. Does NOT append to the ledger;
    the coordinator owns ledger writes."""

    @staticmethod
    def from_experiment(record: dict, raw_result: dict) -> dict:
        return redact({
            "claim_id": record["claim_id"], "repository": record["repository"],
            "commit_sha": record["commit_sha"],
            "source_hash": record["source_hash"],
            "dataset_hash": record["dataset_hash"],
            "model_hash": record["model_hash"],
            "command": record["command"],
            "random_seed": record["seeds"][0], "raw_result": raw_result,
            "evidence_level": record["evidence_level"],
            "status": record["status"], "reviewer": record["reviewer"],
            "limitations": record["limitations"],
            "experiment_id": record["experiment_id"],
            "timestamp": _now(), "environment": record["environment"],
            "hardware": record["hardware"],
            "software_versions": record["software_versions"],
            "manifest_hash": record["manifest"]["manifest_hash"],
        })


class ReproductionPackager:
    @staticmethod
    def package(record: dict, dest_dir) -> dict:
        dest = Path(dest_dir)
        dest.mkdir(parents=True, exist_ok=True)
        manifest_path = dest / "manifest.json"
        record_path = dest / "experiment-record.json"
        manifest_path.write_text(json.dumps(record["manifest"], indent=2,
                                            default=str), encoding="utf-8")
        record_path.write_text(json.dumps(redact(record), indent=2,
                                          default=str), encoding="utf-8")
        return {"manifest": str(manifest_path), "record": str(record_path),
                "manifest_hash": record["manifest"]["manifest_hash"],
                "rerun_command": record["command"]}


# --- 3. Execution Controller / 7. Benchmark Runner --------------------------
def build_manifest(*, seed: int, params: dict, dataset_hash=None,
                   model_hash=None, source_hash=None) -> dict:
    body = {"seed": seed, "params": redact(params),
            "environment": EnvironmentManager.capture(),
            "dataset_hash": dataset_hash, "model_hash": model_hash,
            "source_hash": source_hash, "created_at": _now()}
    body["manifest_hash"] = canonical_hash(body)
    return body


def new_experiment(*, claim_id: str, target_id: str, protocol: str,
                   seeds: list[int], params: dict, command: str,
                   repository: str | None = None, commit_sha=None,
                   source_hash=None, dataset_hash=None, model_hash=None,
                   evidence_level: str = "E1", reviewer: str = "nirl-lab",
                   limitations: str = "", baselines=None,
                   acceptance_criteria=None,
                   raw_results_reference: str = "") -> dict:
    manifest = build_manifest(seed=seeds[0], params=params,
                              dataset_hash=dataset_hash, model_hash=model_hash,
                              source_hash=source_hash)
    env = manifest["environment"]
    record = {
        "experiment_id": experiment_id_for(
            {"claim_id": claim_id, "protocol": protocol, "seeds": seeds,
             "params": redact(params), "dataset_hash": dataset_hash,
             "model_hash": model_hash}),
        "claim_id": claim_id, "target_id": target_id, "protocol": protocol,
        "environment": env, "seeds": list(seeds), "status": "QUEUED",
        "started_at": None, "finished_at": None,
        "acceptance_criteria": acceptance_criteria or [],
        "metrics": {}, "baselines": baselines or [],
        "raw_results_reference": raw_results_reference,
        "sandbox": {"kind": "in-process", "note": "trusted lab code only"},
        "repository": repository, "commit_sha": commit_sha,
        "source_hash": source_hash, "dataset_hash": dataset_hash,
        "model_hash": model_hash, "command": command,
        "params": redact(params), "evidence_level": evidence_level,
        "reviewer": reviewer, "limitations": limitations,
        "hardware": {"machine": env["machine"], "cpu_count": env["cpu_count"]},
        "software_versions": env["software_versions"], "manifest": manifest,
    }
    return record


class ExecutionController:
    """Runs a callable per seed, collecting metrics; failures are recorded,
    never swallowed into a PASS."""

    def __init__(self, registry: ExperimentRegistry | None = None):
        self.registry = registry or ExperimentRegistry()
        self.collector = MetricsCollector()

    def run(self, record: dict, fn) -> dict:
        record["status"] = "RUNNING"
        record["started_at"] = _now()
        self.collector = MetricsCollector()
        t0 = time.time()
        per_seed, errors = [], []
        for seed in record["seeds"]:
            try:
                result = fn(seed)
                per_seed.append({"seed": seed, "result": result})
                for key, value in (result.items() if isinstance(result, dict)
                                   else []):
                    if isinstance(value, (int, float)):
                        self.collector.record(key, value)
            except Exception as exc:  # noqa: BLE001 - recorded, not hidden
                errors.append({"seed": seed, "error": f"{type(exc).__name__}: {exc}"})
        record["finished_at"] = _now()
        record["duration_s"] = time.time() - t0
        record["metrics"] = {name: StatisticalAnalyzer.summarise(vals)
                             for name, vals in self.collector.series().items()}
        record["per_seed_results"] = per_seed
        record["errors"] = errors
        record["status"] = ("FAIL" if errors and not per_seed else
                            "INCONCLUSIVE" if errors else "PASS")
        self.registry.register(record)
        return record


class BenchmarkRunner:
    """Thin protocol wrapper: named suites, each returning a result dict with
    its own status/baseline/conditions. No cross-suite aggregate score."""

    def __init__(self):
        self.suites: dict[str, object] = {}

    def register_suite(self, name: str, fn) -> None:
        self.suites[name] = fn

    def run_all(self) -> dict:
        results = {}
        for name, fn in self.suites.items():
            t0 = time.time()
            try:
                results[name] = fn()
            except Exception as exc:  # noqa: BLE001
                results[name] = {"suite": name, "status": "FAIL",
                                 "error": f"{type(exc).__name__}: {exc}"}
            results[name]["duration_s"] = time.time() - t0
        return {"suites": results, "aggregate_score": None,
                "aggregate_note": "Metrics across suites are not comparable; "
                                  "no single score is computed."}
