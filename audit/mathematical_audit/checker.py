"""Mathematical auditor: equation/boundary/numerical-stability checks with measured error."""
import math
import numpy as np

def check_identity(fn, cases, tol=1e-9, name="identity"):
    errors = []
    for case in cases:
        lhs, rhs = fn(*case) if isinstance(case, tuple) else fn(case)
        errors.append(abs(float(lhs)-float(rhs)))
    return {"check": name, "cases": len(cases), "max_abs_error": max(errors) if errors else None,
            "tol": tol, "pass": bool(errors) and max(errors) <= tol}

def boundary_sweep(fn, values, name="boundary"):
    out = []
    for v in values:
        try:
            r = fn(v)
            out.append({"input": v, "output": float(r), "finite": math.isfinite(float(r))})
        except Exception as e:
            out.append({"input": v, "error": f"{type(e).__name__}: {e}", "finite": False})
    return {"check": name, "results": out,
            "all_finite": all(r["finite"] for r in out)}

def numerical_stability(fn, x, eps=1e-8, name="stability"):
    base = float(fn(x))
    perturbed = float(fn(x+eps))
    return {"check": name, "x": x, "f_x": base, "f_x_plus_eps": perturbed,
            "abs_change": abs(perturbed-base), "eps": eps}

def gram_preservation(d=64, n=32, seed=0):
    """UCB-relevant: orthogonal rotation preserves the Gram matrix exactly."""
    rng = np.random.default_rng(seed)
    X = rng.standard_normal((n, d)); X /= np.linalg.norm(X, axis=1, keepdims=True)
    Q, _ = np.linalg.qr(rng.standard_normal((d, d)))
    err = float(np.max(np.abs(X@X.T - (X@Q)@(X@Q).T)))
    return {"check": "gram_preservation_under_orthogonal_rotation", "d": d, "n": n,
            "max_abs_error": err, "pass": err < 1e-12}
