"""NIRL v3.1 worker-B tests: engine, adapters, provenance, validators,
distributed lab, and the light benchmark suites (no LLM generation)."""
import json

import numpy as np
import pytest

from nirl.benchmark_orchestrator import suites
from nirl.dataset_provenance.provenance import (
    DatasetRegistry, deterministic_split, duplicate_check, leakage_check,
    sensitive_scan)
from nirl.distributed_lab.lab import (
    CentralEvidenceCollector, Node, WorkloadScheduler, experiment_id_for)
from nirl.hardware_profiler.profiler import static_profile
from nirl.mathematical_validator import validator as mv
from nirl.model_adapter_hub.adapters import (
    PROFILES, CostTracker, ModelAdapter, NotRunError, RateLimiter,
    registry_status)
from nirl.scientific_validator import validator as sv
from nirl.universal_experiment_engine.engine import (
    BenchmarkRunner, EvidenceGenerator, ExecutionController,
    ExperimentRegistry, ReproductionPackager, Scheduler, new_experiment,
    validate_record)


def _record(**kw):
    return new_experiment(
        claim_id="TEST", target_id="t", protocol="p", seeds=[0, 1],
        params={"x": 1}, command="pytest", **kw)


def test_experiment_record_full_fields_and_manifest():
    record = _record()
    record["started_at"] = "t"
    assert validate_record(record) == []
    for field in ("experiment_id", "claim_id", "target_id", "protocol",
                  "environment", "seeds", "status", "manifest", "dataset_hash",
                  "model_hash", "source_hash", "evidence_level", "limitations"):
        assert field in record
    manifest = record["manifest"]
    assert manifest["seed"] == 0 and manifest["params"] == {"x": 1}
    assert "platform" in manifest["environment"]
    tampered = json.loads(json.dumps(record))
    tampered["manifest"]["seed"] = 99
    assert any("manifest_hash" in e for e in validate_record(tampered))


def test_experiment_id_deterministic_across_nodes():
    assert _record()["experiment_id"] == _record()["experiment_id"]
    assert experiment_id_for({"a": 1}) == experiment_id_for({"a": 1})
    assert experiment_id_for({"a": 1}) != experiment_id_for({"a": 2})


def test_registry_scheduler_execution_and_evidence(tmp_path):
    scheduler = Scheduler()
    scheduler.submit({"experiment_id": "b"}, priority=1)
    scheduler.submit({"experiment_id": "a"}, priority=0)
    assert scheduler.next()["experiment_id"] == "a"
    assert scheduler.pending() == 1

    registry = ExperimentRegistry()
    controller = ExecutionController(registry)
    record = controller.run(_record(), lambda seed: {"score": seed + 0.5})
    assert record["status"] == "PASS"
    assert record["metrics"]["score"]["mean"] == 1.0
    assert registry.get(record["experiment_id"])["status"] == "PASS"

    evidence = EvidenceGenerator.from_experiment(record, {"score": 1.0})
    assert evidence["experiment_id"] == record["experiment_id"]
    assert evidence["random_seed"] == 0

    package = ReproductionPackager.package(record, tmp_path / "pkg")
    manifest = json.loads(open(package["manifest"]).read())
    assert manifest["manifest_hash"] == record["manifest"]["manifest_hash"]


def test_execution_failure_is_recorded_not_pass():
    controller = ExecutionController()
    record = controller.run(_record(), lambda seed: (_ for _ in ()).throw(
        RuntimeError("boom")))
    assert record["status"] == "FAIL" and record["errors"]


def test_benchmark_runner_no_aggregate_score():
    runner = BenchmarkRunner()
    runner.register_suite("x", lambda: {"suite": "x", "status": "PASS"})
    runner.register_suite("y", lambda: 1 / 0)
    report = runner.run_all()
    assert report["aggregate_score"] is None
    assert report["suites"]["y"]["status"] == "FAIL"


def test_adapter_profiles_and_not_run_gate(monkeypatch):
    assert set(PROFILES) == {
        "openai", "anthropic", "google", "deepseek", "qwen", "llama",
        "mistral", "gemma", "ollama", "llama.cpp", "vllm", "hf-transformers"}
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    adapter = ModelAdapter(provider="openai", model="m")
    assert adapter.credential_present() is False
    with pytest.raises(NotRunError):
        adapter.generate("hi")
    # Even with a (fake) key present, no network without explicit gate,
    # and the value never appears in status output.
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-value")
    assert adapter.credential_present() is True
    assert "fake-test-value" not in json.dumps(adapter.status())
    with pytest.raises(NotRunError):
        adapter.generate("hi")
    status = registry_status()
    assert "fake-test-value" not in json.dumps(status)


def test_cost_and_rate_limit():
    cost = CostTracker()
    cost.record(1000, 500)
    assert cost.summary()["estimated_cost"] is None  # rates unknown, not invented
    priced = CostTracker(input_rate_per_1k=1.0, output_rate_per_1k=2.0)
    priced.record(1000, 500)
    assert priced.summary()["estimated_cost"] == 2.0
    limiter = RateLimiter(requests_per_minute=60)
    assert limiter.acquire()["allowed"] is True
    assert RateLimiter.backoff_s(2) == 4.0
    assert RateLimiter.backoff_s(0, retry_after="7") == 7.0


def test_dataset_provenance(tmp_path):
    path = tmp_path / "data.npz"
    np.savez(path, A=np.ones((4, 3)), words=np.array(["a", "b", "c", "d"]))
    registry = DatasetRegistry()
    record = registry.register("d", path, source="test", license=None)
    assert record["status"] == "REGISTERED" and record["license"] is None
    assert record["arrays"]["A"]["shape"] == [4, 3]
    assert registry.verify_integrity("d")["valid"] is True
    missing = registry.register("nope", tmp_path / "absent.bin", source="test")
    assert missing["status"] == "NOT_RUN"

    train = np.array([[1.0, 2.0], [3.0, 4.0]])
    test = np.array([[3.0, 4.0], [5.0, 6.0]])
    assert leakage_check(train, test)["exact_overlap_rows"] == 1
    assert duplicate_check(np.array([[1.0], [1.0], [2.0]]))["duplicate_rows"] == 1
    split = deterministic_split(100, seed=0)
    assert len(split["test_idx"]) == 20
    assert not set(split["train_idx"]) & set(split["test_idx"])
    scan = sensitive_scan(["mail me at a@b.com", "nothing here"])
    assert scan["matches_by_kind"]["email"] == 1
    assert "a@b.com" not in json.dumps(scan)


def test_distributed_lab():
    scheduler = WorkloadScheduler([
        Node("n1", cpu_cores=4, ram_bytes=8 << 30),
        Node("n2", cpu_cores=2, ram_bytes=2 << 30)])
    result = scheduler.assign([
        {"task_id": "big", "weight": 4, "ram_bytes": 4 << 30},
        {"task_id": "small", "weight": 1},
        {"task_id": "huge", "weight": 1, "ram_bytes": 64 << 30}])
    assert result["assignments"]["big"] == "n1"
    assert result["unassigned"][0]["task_id"] == "huge"

    collector = CentralEvidenceCollector()
    record = {"experiment_id": "e1", "status": "PASS"}
    assert collector.submit("n1", record)["accepted"] is True
    assert collector.submit("n2", record)["duplicate"] is True
    conflict = collector.submit("n2", {"experiment_id": "e1", "status": "FAIL"})
    assert conflict["accepted"] is False
    assert collector.verify_chain()["valid"] is True


def test_validators_against_analytic():
    assert mv.rk4_ode_check()["observed_convergence_orders"][0] == pytest.approx(4, abs=0.2)
    assert mv.integral_check(np.sin, 0, np.pi, 2.0)["quad_abs_error"] < 1e-10
    prop = mv.error_propagation_check(seed=0, n=50_000)
    assert prop["mc_var_rel_error_vs_exact"] < 0.02
    cal = sv.calibration_metrics([0.9, 0.1], [1, 0])
    assert cal["brier"] == pytest.approx(0.01)
    assert sv.required_n_two_sample(0.5)["n_per_group"] == 63
    assert static_profile()["cpu_count"] >= 1


def test_light_benchmark_suites_pass():
    for suite_fn in (suites.mathematical_suite, suites.scientific_suite,
                     suites.security_suite, suites.reproducibility_suite):
        result = suite_fn()
        assert result["status"] == "PASS", (result["suite"], result["results"])
        assert result["baseline"] and result["seeds"]
