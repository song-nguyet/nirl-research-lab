"""Mathematical validation with numpy/scipy (sympy optional).

Every check compares a numerical result against an analytic/reference value
and returns the measured error; nothing is asserted without a number.
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

import numpy as np
from scipy import integrate, linalg


def linear_solve_check(A, b, x_exact=None) -> dict:
    """Solve Ax=b; report residual, condition number, error vs exact if given."""
    A = np.asarray(A, dtype=float)
    b = np.asarray(b, dtype=float)
    x = linalg.solve(A, b)
    out = {
        "residual_norm": float(np.linalg.norm(A @ x - b)),
        "condition_number": float(np.linalg.cond(A)),
        "solution": x.tolist(),
    }
    if x_exact is not None:
        xe = np.asarray(x_exact, dtype=float)
        out["abs_error"] = float(np.linalg.norm(x - xe))
        out["rel_error"] = float(np.linalg.norm(x - xe) / max(np.linalg.norm(xe), 1e-300))
    return out


def derivative_check(f: Callable[[float], float], df_exact: Callable[[float], float],
                     x: float, h: float = 1e-6) -> dict:
    """Central finite difference vs analytic derivative."""
    numeric = (f(x + h) - f(x - h)) / (2 * h)
    exact = df_exact(x)
    return {"numeric": float(numeric), "exact": float(exact),
            "abs_error": float(abs(numeric - exact)), "h": h}


def integral_check(f: Callable[[float], float], a: float, b: float,
                   exact: float) -> dict:
    """Adaptive quadrature (scipy quad) and Simpson vs analytic integral."""
    quad_val, quad_err_est = integrate.quad(f, a, b)
    xs = np.linspace(a, b, 2001)
    simp = integrate.simpson([f(v) for v in xs], x=xs)
    return {
        "quad": float(quad_val), "quad_error_estimate": float(quad_err_est),
        "quad_abs_error": float(abs(quad_val - exact)),
        "simpson": float(simp), "simpson_abs_error": float(abs(simp - exact)),
        "exact": float(exact),
    }


def rk4_ode_check(lam: float = -1.0, t_end: float = 1.0,
                  steps: Sequence[int] = (10, 20, 40, 80)) -> dict:
    """RK4 on y'=lam*y, y(0)=1 vs analytic exp(lam*t); estimate convergence order."""
    errors = {}
    for n in steps:
        h = t_end / n
        y = 1.0
        for _ in range(n):
            k1 = lam * y
            k2 = lam * (y + h / 2 * k1)
            k3 = lam * (y + h / 2 * k2)
            k4 = lam * (y + h * k3)
            y += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        errors[int(n)] = float(abs(y - math.exp(lam * t_end)))
    ns = sorted(errors)
    orders = [math.log(errors[a] / errors[b], 2) for a, b in zip(ns, ns[1:])
              if errors[b] > 0]
    return {"errors_by_steps": {str(k): v for k, v in errors.items()},
            "observed_convergence_orders": [float(o) for o in orders],
            "expected_order": 4.0}


def error_propagation_check(seed: int = 0, n: int = 200_000) -> dict:
    """Monte-Carlo propagation for z=x*y vs first-order (linear) theory.

    x~N(2,0.1), y~N(3,0.2) independent. Linear theory:
    var(z) ~= (y*sigma_x)^2 + (x*sigma_y)^2. Exact var includes sigma_x^2*sigma_y^2.
    """
    rng = np.random.default_rng(seed)
    x = rng.normal(2.0, 0.1, n)
    y = rng.normal(3.0, 0.2, n)
    z = x * y
    linear_var = (3.0 * 0.1) ** 2 + (2.0 * 0.2) ** 2
    exact_var = linear_var + 0.1 ** 2 * 0.2 ** 2
    return {
        "seed": seed, "n": n,
        "mc_mean": float(z.mean()), "exact_mean": 6.0,
        "mc_var": float(z.var(ddof=1)),
        "linear_theory_var": float(linear_var), "exact_var": float(exact_var),
        "mc_var_rel_error_vs_exact": float(abs(z.var(ddof=1) - exact_var) / exact_var),
    }


def accumulation_stability_check(n: int = 1_000_000) -> dict:
    """Sum of 0.1 n times in float32 vs float64 vs exact; pairwise vs naive."""
    exact = 0.1 * n
    naive32 = float(np.float32(0.1) * np.float32(n))  # single multiply reference
    seq32 = np.float32(0.0)
    step = np.float32(0.1)
    for _ in range(min(n, 200_000)):  # bounded loop; scaled below
        seq32 += step
    seq32_scaled = float(seq32) * (n / min(n, 200_000))
    pairwise64 = float(np.sum(np.full(n, 0.1, dtype=np.float64)))
    return {
        "n": n, "exact": exact,
        "float32_multiply_abs_error": float(abs(naive32 - exact)),
        "float32_sequential_scaled_abs_error": float(abs(seq32_scaled - exact)),
        "float64_pairwise_abs_error": float(abs(pairwise64 - exact)),
    }


def identity_check_sympy(expr_lhs: str, expr_rhs: str) -> dict:
    """Symbolic identity check via sympy if available; honest NOT_RUN otherwise."""
    try:
        import sympy
    except ImportError:
        return {"status": "NOT_RUN", "reason": "sympy not installed"}
    diff = sympy.simplify(sympy.sympify(expr_lhs) - sympy.sympify(expr_rhs))
    return {"status": "PASS" if diff == 0 else "FAIL",
            "simplified_difference": str(diff), "sympy_version": sympy.__version__}
