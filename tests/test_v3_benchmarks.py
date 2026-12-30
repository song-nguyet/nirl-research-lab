"""Tests for NIRL v3 benchmarks: stats helpers, split leakage, results schema.

Plain-assert pytest style; also runnable without pytest via
`python3 tests/test_v3_benchmarks.py`.
"""
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "benchmarks" / "v3"))
sys.path.insert(0, str(REPO))

from stats import (achieved_power_paired, cohens_d, mean_ci,  # noqa: E402
                   required_n_paired, required_n_two_sample, wilson_ci)

RESULTS = REPO / "evidence" / "raw_results" / "v3-results.json"
REQUIRED_FIELDS = ["experiment_id", "claim_id", "repository", "commit_sha",
                   "source_hash", "dataset_hash", "model_hash", "command",
                   "random_seed", "raw_result", "evidence_level", "status",
                   "limitations"]
VALID_STATUS = {"PASS", "FAIL", "INCONCLUSIVE", "NOT_RUN"}
VALID_LEVELS = {"E0", "E1", "E2", "E3", "E4"}


def test_stats_mean_ci_known_values():
    r = mean_ci([1, 2, 3, 4, 5])
    assert r["n"] == 5 and abs(r["mean"] - 3.0) < 1e-12
    assert abs(r["std"] - math.sqrt(2.5)) < 1e-12
    # t(4)=2.776, sem=sqrt(2.5/5)
    half = 2.776 * math.sqrt(0.5)
    assert abs(r["ci95_low"] - (3 - half)) < 1e-9
    assert abs(r["ci95_high"] - (3 + half)) < 1e-9
    assert mean_ci([])["mean"] is None
    assert mean_ci([2.0])["ci95_low"] == 2.0


def test_stats_effect_size_and_power():
    assert abs(cohens_d([2, 3, 4], [1, 2, 3], paired=True) - 1e9) > 0  # inf
    d = cohens_d([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], paired=True)
    assert d == 0.0
    d2 = cohens_d([3, 4, 5], [1, 2, 3])  # means 4 vs 2, pooled sd 1
    assert abs(d2 - 2.0) < 1e-12
    # Larger effect -> smaller required n; zero effect -> undefined.
    assert required_n_paired(0.0) is None
    assert required_n_paired(1.0) < required_n_paired(0.5)
    assert required_n_two_sample(0.5) == 2 * required_n_paired(0.5)
    # Classic value: d=0.5 paired, 80% power -> n=32 (normal approx).
    assert required_n_paired(0.5) == 32
    p = achieved_power_paired(0.5, 32)
    assert 0.75 < p < 0.85
    w = wilson_ci(50, 100)
    assert abs(w["p"] - 0.5) < 1e-12 and w["ci95_low"] < 0.5 < w["ci95_high"]
    assert wilson_ci(0, 10)["ci95_low"] == 0.0


def test_split_no_leakage():
    import run_v3
    for seed in range(5):
        tr, te = run_v3.split(seed, 2000, 1500)
        assert len(tr) == 1500 and len(te) == 500
        assert not (set(tr.tolist()) & set(te.tolist()))
        assert set(tr.tolist()) | set(te.tolist()) == set(range(2000))
        info = run_v3.split_info(tr, te)
        assert info["disjoint"] is True
        assert info["train_idx_sha256"] != info["test_idx_sha256"]


def _load_records():
    assert RESULTS.exists(), "run benchmarks/v3/run_v3.py first"
    payload = json.loads(RESULTS.read_text())
    return payload["records"]


def test_results_schema_and_status():
    records = _load_records()
    assert len(records) >= 8
    ids = [r["experiment_id"] for r in records]
    assert len(ids) == len(set(ids)), "duplicate experiment_id"
    claims = {c["claim_id"] for c in
              json.loads((REPO / "evidence/claims.json").read_text())}
    for r in records:
        for field in REQUIRED_FIELDS:
            assert field in r, f"{r['experiment_id']} missing {field}"
        assert r["status"] in VALID_STATUS
        assert r["evidence_level"] in VALID_LEVELS
        assert r["claim_id"] is None or r["claim_id"] in claims
        assert r["commit_sha"] is None or len(r["commit_sha"]) == 40
        assert r["limitations"], "limitations must be stated"
        assert isinstance(r["raw_result"], dict) and r["raw_result"]


def test_no_pass_without_baseline():
    for r in _load_records():
        if r["status"] == "PASS":
            baselines = r["raw_result"].get("baselines")
            assert baselines, f"{r['experiment_id']} PASS without baseline"
            assert "criterion" in r["raw_result"]


def test_not_run_original_path_present():
    records = _load_records()
    not_run = [r for r in records if r["status"] == "NOT_RUN"]
    assert not_run, "original-path NOT_RUN record missing"
    assert any("Docker" in r["limitations"] for r in not_run)


def test_evidence_levels_not_inflated():
    by_id = {r["experiment_id"]: r for r in _load_records()}
    # Synthetic JEPA and protocol simulation must not exceed E1.
    assert by_id["v3-jepa-heldout-synthetic-e1"]["evidence_level"] == "E1"
    assert by_id["v3-ntp-protocol-sim-e1"]["evidence_level"] == "E1"
    assert by_id["v3-ucb-privacy-attacks-e1"]["evidence_level"] == "E1"
    # Real-data records are E2.
    assert by_id["v3-holo-anchor-alignment-e2"]["evidence_level"] == "E2"
    assert by_id["v3-jko-bridge-heldout-e2"]["evidence_level"] == "E2"


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                print("FAIL", name, repr(exc))
    sys.exit(1 if failures else 0)
