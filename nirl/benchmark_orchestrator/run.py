"""Run the v3.1 benchmark matrix and write evidence/raw_results JSON.

Usage: python3 -m nirl.benchmark_orchestrator.run [--llama-timeout 90]
Does NOT append to the evidence ledger (coordinator owns ledger writes).
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from nirl.benchmark_orchestrator import suites
from nirl.universal_experiment_engine.engine import (
    BenchmarkRunner, EnvironmentManager)


def run_all(llama_timeout_s: float = 90.0) -> dict:
    runner = BenchmarkRunner()
    runner.register_suite("mathematical", suites.mathematical_suite)
    runner.register_suite(
        "ai_capability",
        lambda: suites.ai_capability_suite(llama_timeout_s=llama_timeout_s))
    runner.register_suite("scientific", suites.scientific_suite)
    runner.register_suite("security", suites.security_suite)
    runner.register_suite("hardware", suites.hardware_suite)
    runner.register_suite("reproducibility", suites.reproducibility_suite)
    report = runner.run_all()
    report.update({
        "benchmark": "nirl-v31-benchmark-matrix",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "environment": EnvironmentManager.capture(),
        "command": "python3 -m nirl.benchmark_orchestrator.run",
    })
    return report


def main() -> int:
    ap = argparse.ArgumentParser(prog="nirl-v31-benchmarks")
    ap.add_argument("--llama-timeout", type=float, default=90.0)
    ap.add_argument("--out", default=str(
        suites.REPO_ROOT / "evidence" / "raw_results" / "v31-benchmarks.json"))
    args = ap.parse_args()
    report = run_all(llama_timeout_s=args.llama_timeout)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    for name, suite in report["suites"].items():
        print(f"{name}: {suite['status']} ({suite['duration_s']:.1f}s)")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
