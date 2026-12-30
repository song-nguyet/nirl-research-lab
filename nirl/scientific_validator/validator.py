"""Scientific validation: hypothesis tests, calibration, sensitivity, power.

Built on scipy. Synthetic-data helpers are labelled E1 by callers; this module
only computes statistics, it does not upgrade evidence levels.
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

import numpy as np
from scipy import stats


def two_sample_ttest(a, b) -> dict:
    a, b = np.asarray(a, float), np.asarray(b, float)
    t, p = stats.ttest_ind(a, b, equal_var=False)  # Welch
    pooled = math.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1))
                       / (len(a) + len(b) - 2))
    d = float((a.mean() - b.mean()) / pooled) if pooled > 0 else float("nan")
    return {"t": float(t), "p_value": float(p), "cohens_d": d,
            "mean_a": float(a.mean()), "mean_b": float(b.mean()),
            "n_a": int(len(a)), "n_b": int(len(b))}


def type_i_error_rate(seed: int = 0, trials: int = 2000, n: int = 30,
                      alpha: float = 0.05) -> dict:
    """Empirical false-positive rate of Welch t-test under H0 (synthetic, E1)."""
    rng = np.random.default_rng(seed)
    rejects = 0
    for _ in range(trials):
        _, p = stats.ttest_ind(rng.normal(0, 1, n), rng.normal(0, 1, n),
                               equal_var=False)
        rejects += bool(p < alpha)
    rate = rejects / trials
    # Wilson 95% CI for the rate.
    z = 1.959964
    denom = 1 + z * z / trials
    centre = (rate + z * z / (2 * trials)) / denom
    half = z * math.sqrt(rate * (1 - rate) / trials + z * z / (4 * trials ** 2)) / denom
    return {"seed": seed, "trials": trials, "n_per_group": n, "alpha": alpha,
            "empirical_rate": float(rate),
            "wilson_ci95": [float(centre - half), float(centre + half)]}


def calibration_metrics(probabilities, outcomes, bins: int = 10) -> dict:
    """Brier score + expected calibration error (ECE) for binary outcomes."""
    p = np.asarray(probabilities, float)
    y = np.asarray(outcomes, float)
    if p.shape != y.shape or len(p) == 0:
        raise ValueError("probabilities/outcomes must be non-empty and same shape")
    brier = float(np.mean((p - y) ** 2))
    edges = np.linspace(0.0, 1.0, bins + 1)
    ece, table = 0.0, []
    for i in range(bins):
        mask = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= edges[i + 1])
        if mask.sum() == 0:
            continue
        conf, acc = float(p[mask].mean()), float(y[mask].mean())
        ece += mask.mean() * abs(acc - conf)
        table.append({"bin": [float(edges[i]), float(edges[i + 1])],
                      "count": int(mask.sum()), "mean_prob": conf,
                      "empirical_rate": acc})
    return {"brier": brier, "ece": float(ece), "bins": table, "n": int(len(p))}


def sensitivity_oat(f: Callable[[np.ndarray], float], x0: Sequence[float],
                    rel_step: float = 0.01) -> dict:
    """One-at-a-time relative sensitivity (elasticity) of f at x0."""
    x0 = np.asarray(x0, float)
    base = f(x0)
    out = []
    for i in range(len(x0)):
        xp = x0.copy()
        step = rel_step * x0[i] if x0[i] != 0 else rel_step
        xp[i] += step
        deriv = (f(xp) - base) / step
        elasticity = deriv * x0[i] / base if base != 0 else float("nan")
        out.append({"index": i, "partial_derivative": float(deriv),
                    "elasticity": float(elasticity)})
    return {"base_value": float(base), "sensitivities": out}


def benjamini_hochberg(p_values: Sequence[float], alpha: float = 0.05) -> dict:
    p = np.asarray(p_values, float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / (np.arange(m) + 1)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1].clip(max=1.0)
    q = np.empty(m)
    q[order] = q_sorted
    return {"q_values": q.tolist(), "rejected": (q < alpha).tolist(), "alpha": alpha}


def required_n_two_sample(effect_d: float, alpha: float = 0.05,
                          power: float = 0.80) -> dict:
    """Normal-approximation sample size per group for a two-sample comparison."""
    if effect_d <= 0:
        raise ValueError("effect_d must be positive")
    z_a = stats.norm.ppf(1 - alpha / 2)
    z_b = stats.norm.ppf(power)
    n = 2 * ((z_a + z_b) / effect_d) ** 2
    return {"effect_d": effect_d, "alpha": alpha, "power": power,
            "n_per_group": int(math.ceil(n)), "approximation": "normal"}
