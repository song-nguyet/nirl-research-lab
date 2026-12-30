"""Small-sample statistics helpers for NIRL v3 benchmarks (numpy + stdlib only).

Conventions: 95% CIs use Student-t critical values (table for df<=30, normal
1.96 beyond). Effect sizes are Cohen's d. Power/sample-size uses the normal
approximation for a two-sided test at alpha=0.05, power=0.80 unless stated.
These are descriptive aids, not a substitute for a pre-registered analysis.
"""
import math

# Two-sided 95% Student-t critical values by degrees of freedom.
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
        7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
        13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101,
        19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064,
        25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042}
_Z = {0.80: 0.8416, 0.90: 1.2816, 0.95: 1.6449, 0.975: 1.9600, 0.995: 2.5758}


def t_crit_95(df):
    if df < 1:
        return float("nan")
    return _T95.get(int(df), 1.9600)


def mean_ci(values):
    """Return dict(mean, std, n, ci95_low, ci95_high, sem) for a sample."""
    xs = [float(v) for v in values]
    n = len(xs)
    if n == 0:
        return {"mean": None, "std": None, "n": 0, "ci95_low": None,
                "ci95_high": None, "sem": None}
    mean = sum(xs) / n
    if n == 1:
        return {"mean": mean, "std": 0.0, "n": 1, "ci95_low": mean,
                "ci95_high": mean, "sem": 0.0}
    var = sum((x - mean) ** 2 for x in xs) / (n - 1)
    std = math.sqrt(var)
    sem = std / math.sqrt(n)
    half = t_crit_95(n - 1) * sem
    return {"mean": mean, "std": std, "n": n, "ci95_low": mean - half,
            "ci95_high": mean + half, "sem": sem}


def cohens_d(a, b, paired=False):
    """Cohen's d of (a - b). Paired: d_z on per-pair differences."""
    a = [float(x) for x in a]
    b = [float(x) for x in b]
    if paired:
        if len(a) != len(b) or len(a) < 2:
            return None
        diffs = [x - y for x, y in zip(a, b)]
        m = sum(diffs) / len(diffs)
        var = sum((d - m) ** 2 for d in diffs) / (len(diffs) - 1)
        sd = math.sqrt(var)
        return m / sd if sd > 0 else (0.0 if m == 0 else float("inf"))
    if len(a) < 2 or len(b) < 2:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    pooled = math.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) /
                       (len(a) + len(b) - 2))
    return (ma - mb) / pooled if pooled > 0 else (
        0.0 if ma == mb else float("inf"))


def wilson_ci(successes, n, z=1.9600):
    """Wilson score interval for a binomial proportion."""
    if n <= 0:
        return {"p": None, "ci95_low": None, "ci95_high": None, "n": 0}
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {"p": p, "ci95_low": max(0.0, centre - half),
            "ci95_high": min(1.0, centre + half), "n": n}


def required_n_paired(effect_d, alpha=0.05, power=0.80):
    """Pairs needed to detect paired effect d (normal approx, two-sided)."""
    if effect_d is None or effect_d == 0 or not math.isfinite(effect_d):
        return None
    z_alpha = _Z[1 - alpha / 2]
    z_power = _Z[power]
    return math.ceil(((z_alpha + z_power) / abs(effect_d)) ** 2)


def required_n_two_sample(effect_d, alpha=0.05, power=0.80):
    """Per-group n for a two-sample comparison (normal approximation)."""
    n = required_n_paired(effect_d, alpha, power)
    return None if n is None else 2 * n


def achieved_power_paired(effect_d, n, alpha=0.05):
    """Approximate power of a paired test with n pairs and effect d."""
    if effect_d is None or n < 2 or not math.isfinite(effect_d):
        return None
    z_alpha = _Z[1 - alpha / 2]
    x = abs(effect_d) * math.sqrt(n) - z_alpha
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def summarize(values):
    """mean_ci plus raw per-seed values, JSON-ready."""
    out = mean_ci(values)
    out["values"] = [float(v) for v in values]
    return out
