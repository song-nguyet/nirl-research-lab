"""Real hardware profiling of the machine the code runs on (no estimates
presented as measurements: every number below is timed/read at call time)."""
from __future__ import annotations

import os
import platform
import statistics
import time

import numpy as np


def _cpu_model() -> str:
    try:
        for line in open("/proc/cpuinfo", encoding="utf-8", errors="ignore"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def _meminfo() -> dict:
    out = {}
    try:
        for line in open("/proc/meminfo", encoding="utf-8", errors="ignore"):
            key, _, rest = line.partition(":")
            if key in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                out[key] = int(rest.split()[0]) * 1024  # kB -> bytes
    except OSError:
        pass
    return out


def static_profile() -> dict:
    mem = _meminfo()
    return {
        "platform": platform.platform(), "machine": platform.machine(),
        "cpu_model": _cpu_model(), "cpu_count": os.cpu_count(),
        "ram_total_bytes": mem.get("MemTotal"),
        "ram_available_bytes": mem.get("MemAvailable"),
        "swap_total_bytes": mem.get("SwapTotal"),
        "python": platform.python_version(),
        "numpy": np.__version__,
    }


def _timed(fn, reps: int) -> list[float]:
    times = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t0)
    return times


def _summarise(times: list[float]) -> dict:
    mean = statistics.fmean(times)
    sd = statistics.stdev(times) if len(times) > 1 else 0.0
    half = 1.959964 * sd / (len(times) ** 0.5) if len(times) > 1 else 0.0
    return {"reps": len(times), "mean_s": mean, "stdev_s": sd,
            "ci95_s": [mean - half, mean + half],
            "min_s": min(times), "max_s": max(times)}


def matmul_throughput(n: int = 512, reps: int = 5, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    a = rng.standard_normal((n, n), dtype=np.float64)
    b = rng.standard_normal((n, n), dtype=np.float64)
    a @ b  # warm-up (BLAS thread pool / page-in)
    times = _timed(lambda: a @ b, reps)
    s = _summarise(times)
    s.update({"n": n, "dtype": "float64",
              "gflops_at_mean": 2.0 * n ** 3 / s["mean_s"] / 1e9})
    return s


def memory_bandwidth(mb: int = 64, reps: int = 5) -> dict:
    src = np.ones(mb * 1024 * 1024 // 8, dtype=np.float64)
    dst = np.empty_like(src)
    np.copyto(dst, src)
    times = _timed(lambda: np.copyto(dst, src), reps)
    s = _summarise(times)
    # copy reads + writes: 2 * size bytes moved.
    s.update({"size_mb": mb,
              "gb_per_s_at_mean": 2.0 * src.nbytes / s["mean_s"] / 1e9})
    return s


def small_op_latency(dim: int = 384, reps: int = 200, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    a = rng.standard_normal(dim)
    b = rng.standard_normal(dim)
    float(a @ b)
    times = _timed(lambda: float(a @ b), reps)
    s = _summarise(times)
    s.update({"dim": dim, "mean_us": s["mean_s"] * 1e6,
              "median_us": statistics.median(times) * 1e6})
    return s


def full_profile() -> dict:
    return {"static": static_profile(),
            "matmul": matmul_throughput(),
            "memory_bandwidth": memory_bandwidth(),
            "small_op_latency": small_op_latency()}
