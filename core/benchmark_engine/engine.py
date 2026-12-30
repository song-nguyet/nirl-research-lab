"""Benchmark engine: multi-seed runs, confidence intervals, latency/throughput/memory."""
import math, resource, statistics, time

def mean_ci(values, confidence=0.95):
    n = len(values)
    if n == 0:
        return {"n": 0}
    mean = statistics.fmean(values)
    if n == 1:
        return {"n": 1, "mean": mean, "ci95": [mean, mean], "std": 0.0}
    std = statistics.stdev(values)
    # t critical values for small n, normal approx beyond
    tcrit = {2:12.706,3:4.303,4:3.182,5:2.776,6:2.571,7:2.447,8:2.365,9:2.306,10:2.262}.get(n, 1.96)
    half = tcrit * std / math.sqrt(n)
    return {"n": n, "mean": mean, "std": std, "ci95": [mean-half, mean+half],
            "min": min(values), "max": max(values)}

def classification_metrics(y_true, y_pred):
    labels = sorted(set(y_true) | set(y_pred))
    tp = sum(1 for a,b in zip(y_true,y_pred) if a==b)
    per = {}
    for lab in labels:
        tpi = sum(1 for a,b in zip(y_true,y_pred) if a==lab and b==lab)
        fpi = sum(1 for a,b in zip(y_true,y_pred) if a!=lab and b==lab)
        fni = sum(1 for a,b in zip(y_true,y_pred) if a==lab and b!=lab)
        prec = tpi/(tpi+fpi) if tpi+fpi else 0.0
        rec = tpi/(tpi+fni) if tpi+fni else 0.0
        per[str(lab)] = {"precision": prec, "recall": rec,
                         "f1": 2*prec*rec/(prec+rec) if prec+rec else 0.0}
    return {"accuracy": tp/len(y_true) if y_true else 0.0, "per_label": per}

def run_benchmark(fn, seeds, name="benchmark"):
    """fn(seed) -> dict of numeric metrics. Returns per-metric CI + resource usage."""
    per_seed, latencies = [], []
    mem_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    t_all = time.perf_counter()
    for seed in seeds:
        t0 = time.perf_counter()
        per_seed.append(fn(seed))
        latencies.append(time.perf_counter()-t0)
    total = time.perf_counter()-t_all
    mem_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    metrics = {}
    for key in per_seed[0]:
        vals = [r[key] for r in per_seed if isinstance(r.get(key), (int,float))]
        if vals:
            metrics[key] = mean_ci(vals)
    return {"name": name, "seeds": list(seeds), "per_seed": per_seed, "metrics": metrics,
            "latency_s": mean_ci(latencies), "total_time_s": total,
            "throughput_runs_per_s": len(seeds)/total if total else None,
            "peak_rss_kb_delta": max(0, mem_after-mem_before)}
