"""Mathematical engine (NIRL V2): lightweight numeric / symbolic-lite verification.

Scope (honest limits): this is NOT a computer-algebra system. It verifies
formulas numerically over sampled domains (numpy), probes boundary values,
estimates numerical stability / conditioning, propagates input error
(linearised and Monte-Carlo), and fits empirical complexity exponents.
A numeric pass over sampled points is evidence, not a proof; identities
that must hold for all inputs still need a symbolic proof or exhaustive
finite-domain enumeration (see benchmarks/phase34 Heyting checks).
"""
from __future__ import annotations

import math
import time

import numpy as np


def _as_float_array(x):
    return np.asarray(x, dtype=float)


def verify_formula(fn, reference, samples, tol=1e-9, rtol=1e-7, name="formula"):
    """Compare fn vs an independent reference implementation over samples.

    samples: iterable of argument tuples (or scalars). Returns max abs/rel
    error and pass flag. Non-finite outputs count as failures unless both
    sides are non-finite with the same sign.
    """
    abs_err, rel_err, failures = [], [], 0
    n = 0
    for s in samples:
        args = s if isinstance(s, tuple) else (s,)
        n += 1
        try:
            a = _as_float_array(fn(*args)).ravel()
            b = _as_float_array(reference(*args)).ravel()
        except Exception:
            failures += 1
            continue
        if a.shape != b.shape:
            failures += 1
            continue
        both_inf = np.isinf(a) & np.isinf(b) & (np.sign(a) == np.sign(b))
        finite = np.isfinite(a) & np.isfinite(b)
        if not np.all(both_inf | finite):
            failures += 1
            continue
        if np.any(finite):
            d = np.abs(a[finite] - b[finite])
            abs_err.append(float(d.max()))
            rel_err.append(float((d / np.maximum(np.abs(b[finite]), 1e-300)).max()))
    max_abs = max(abs_err) if abs_err else None
    max_rel = max(rel_err) if rel_err else None
    ok = failures == 0 and n > 0 and (
        (max_abs is not None and max_abs <= tol)
        or (max_rel is not None and max_rel <= rtol)
        or (max_abs is None and failures == 0)
    )
    return {"check": name, "samples": n, "failures": failures,
            "max_abs_error": max_abs, "max_rel_error": max_rel,
            "tol": tol, "rtol": rtol, "pass": bool(ok)}


def check_identity(lhs_fn, rhs_fn, samples, tol=1e-9, name="identity"):
    """Numeric identity check lhs(x) == rhs(x) over sampled x (symbolic-lite)."""
    return verify_formula(lhs_fn, rhs_fn, samples, tol=tol, name=name)


def boundary_sweep(fn, values, name="boundary"):
    """Evaluate fn at boundary/extreme values; report finiteness per point."""
    out = []
    for v in values:
        try:
            r = fn(v)
            arr = _as_float_array(r)
            out.append({"input": _jsonable(v), "output": _jsonable(r),
                        "finite": bool(np.all(np.isfinite(arr)))})
        except Exception as e:  # boundary behaviour is data, not a crash
            out.append({"input": _jsonable(v), "error": f"{type(e).__name__}: {e}",
                        "finite": False})
    return {"check": name, "results": out,
            "all_finite": all(r["finite"] for r in out),
            "n_finite": sum(r["finite"] for r in out), "n": len(out)}


def jacobian_fd(fn, x, eps=1e-6):
    """Central-difference Jacobian of fn: R^n -> R^m at x."""
    x = _as_float_array(x).ravel()
    f0 = _as_float_array(fn(x)).ravel()
    J = np.empty((f0.size, x.size))
    for j in range(x.size):
        step = eps * max(1.0, abs(x[j]))
        xp, xm = x.copy(), x.copy()
        xp[j] += step
        xm[j] -= step
        J[:, j] = (_as_float_array(fn(xp)).ravel()
                   - _as_float_array(fn(xm)).ravel()) / (2 * step)
    return J


def numerical_stability(fn, x, eps=1e-8, name="stability"):
    """Local conditioning: ||J||_2 (absolute) and relative condition estimate."""
    x = _as_float_array(x).ravel()
    fx = _as_float_array(fn(x)).ravel()
    J = jacobian_fd(fn, x, eps=max(eps, 1e-7))
    jnorm = float(np.linalg.norm(J, 2)) if J.size else 0.0
    rel = jnorm * float(np.linalg.norm(x)) / max(float(np.linalg.norm(fx)), 1e-300)
    return {"check": name, "x": x.tolist(), "f_x": fx.tolist(),
            "jacobian_spectral_norm": jnorm,
            "relative_condition_estimate": float(rel),
            "well_conditioned": bool(rel < 1e6)}


def lipschitz_estimate(fn, samples, name="lipschitz"):
    """Empirical Lipschitz constant over sampled pairs (lower bound only)."""
    pts = [_as_float_array(s).ravel() for s in samples]
    vals = [_as_float_array(fn(p)).ravel() for p in pts]
    best = 0.0
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            dx = float(np.linalg.norm(pts[i] - pts[j]))
            if dx > 0:
                best = max(best, float(np.linalg.norm(vals[i] - vals[j])) / dx)
    return {"check": name, "samples": len(pts),
            "lipschitz_lower_bound": best}


def propagate_error_linear(fn, x, input_std, name="error_propagation_linear"):
    """First-order error propagation: sigma_out^2 ~= sum_j (df/dx_j sigma_j)^2."""
    x = _as_float_array(x).ravel()
    sigma = _as_float_array(input_std).ravel()
    if sigma.size == 1:
        sigma = np.full(x.shape, float(sigma[0]))
    J = jacobian_fd(fn, x)
    out_std = np.sqrt(np.sum((J * sigma) ** 2, axis=1))
    return {"check": name, "output_std": out_std.tolist(),
            "max_output_std": float(out_std.max()) if out_std.size else None}


def propagate_error_mc(fn, x, input_std, n=4000, seed=0,
                       name="error_propagation_mc"):
    """Monte-Carlo error propagation with Gaussian input perturbations."""
    rng = np.random.default_rng(seed)
    x = _as_float_array(x).ravel()
    sigma = _as_float_array(input_std).ravel()
    if sigma.size == 1:
        sigma = np.full(x.shape, float(sigma[0]))
    outs = np.array([_as_float_array(fn(x + rng.normal(0, sigma))).ravel()
                     for _ in range(n)])
    return {"check": name, "n": n, "seed": seed,
            "output_mean": outs.mean(axis=0).tolist(),
            "output_std": outs.std(axis=0, ddof=1).tolist(),
            "max_output_std": float(outs.std(axis=0, ddof=1).max())}


def fit_complexity(sizes, times):
    """Fit time ~ c * size^p by log-log least squares; report exponent + R^2."""
    s = np.log(_as_float_array(sizes))
    t = np.log(np.maximum(_as_float_array(times), 1e-12))
    A = np.vstack([s, np.ones_like(s)]).T
    coef, *_ = np.linalg.lstsq(A, t, rcond=None)
    pred = A @ coef
    ss_res = float(np.sum((t - pred) ** 2))
    ss_tot = float(np.sum((t - t.mean()) ** 2))
    return {"exponent": float(coef[0]), "log_constant": float(coef[1]),
            "r_squared": 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0,
            "sizes": [float(v) for v in sizes],
            "times": [float(v) for v in times]}


def measure_complexity(fn, sizes, repeats=3, name="complexity"):
    """Time fn(size) at each size (best of repeats) and fit the exponent.

    Timing on a shared VM is noisy; treat the exponent as indicative and
    prefer operation counts when available.
    """
    times = []
    for size in sizes:
        best = math.inf
        for _ in range(repeats):
            t0 = time.perf_counter()
            fn(size)
            best = min(best, time.perf_counter() - t0)
        times.append(best)
    out = fit_complexity(sizes, times)
    out["check"] = name
    return out


def _jsonable(v):
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, (np.floating, np.integer)):
        return float(v)
    return v
