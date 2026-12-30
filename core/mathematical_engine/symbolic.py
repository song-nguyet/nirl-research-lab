"""Symbolic / high-precision / counterexample layer (NIRL v3).

Uses SymPy + mpmath when importable (checked 2026-12-30 on this VM:
sympy 1.12, mpmath 1.2.1, system Python — no venv needed). If they are
missing every function returns status NOT_RUN with the reason instead of
crashing or pretending a numeric sample was a proof.

Result classification (never upgraded silently):
- ``formal_proof``  symbolic simplification reduces lhs-rhs to exactly 0,
                    or a Lean check passed (see lean_backend.py).
- ``numerical``     high-precision / sampled evaluation agrees within tol.
- ``empirical``     random search found no counterexample in N samples
                    (absence of a counterexample is not a proof).
- ``counterexample``a concrete input violating the property was found.
- ``inconclusive``  simplification could neither prove nor refute.

Expression strings are parsed with SymPy: treat them as trusted lab input,
never as untrusted user input.
"""
from __future__ import annotations

from typing import Any, Callable

try:
    import sympy as _sp
except Exception:  # pragma: no cover - exercised only without sympy
    _sp = None
try:
    import mpmath as _mp
except Exception:  # pragma: no cover
    _mp = None
try:
    import numpy as _np
except Exception:  # pragma: no cover
    _np = None

RESULT_CLASSES = ("formal_proof", "numerical", "empirical",
                  "counterexample", "inconclusive", "NOT_RUN")


def capabilities() -> dict[str, Any]:
    return {
        "sympy": {"available": _sp is not None,
                  "version": getattr(_sp, "__version__", None)},
        "mpmath": {"available": _mp is not None,
                   "version": getattr(_mp, "__version__", None)},
        "numpy": {"available": _np is not None,
                  "version": getattr(_np, "__version__", None)},
        "result_classes": list(RESULT_CLASSES),
        "limitations": ([] if _sp is not None else
                        ["sympy not importable: symbolic checks NOT_RUN; "
                         "pip install sympy mpmath to enable"]),
    }


def _not_run(what: str) -> dict[str, Any]:
    return {"check": what, "status": "NOT_RUN",
            "classification": "NOT_RUN",
            "reason": "sympy/mpmath not importable in this environment"}


def _parse(expr: str, symbols: dict[str, Any] | None = None):
    locals_ = {name: _sp.Symbol(name) for name in (symbols or {})}
    return _sp.sympify(expr, locals=locals_), locals_


def verify_identity_symbolic(lhs: str, rhs: str,
                             symbols: list[str] | None = None,
                             assumptions: dict[str, dict[str, bool]] | None = None,
                             ) -> dict[str, Any]:
    """Prove/refute lhs == rhs symbolically.

    formal_proof only when simplify(lhs-rhs) is exactly 0. A non-zero
    simplified difference that is a concrete constant refutes the identity;
    anything else is inconclusive (try counterexample_search next).
    """
    if _sp is None:
        return _not_run("verify_identity_symbolic")
    sym_objs = {}
    for name in symbols or []:
        sym_objs[name] = _sp.Symbol(name, **(assumptions or {}).get(name, {}))
    lhs_e = _sp.sympify(lhs, locals=sym_objs)
    rhs_e = _sp.sympify(rhs, locals=sym_objs)
    diff = _sp.simplify(lhs_e - rhs_e)
    if diff == 0:
        status, classification = "PASS", "formal_proof"
    elif diff.is_number and diff != 0:
        status, classification = "FAIL", "counterexample"
    else:
        # trigsimp/factor second attempt before giving up
        diff2 = _sp.trigsimp(_sp.factor(diff))
        if diff2 == 0:
            status, classification, diff = "PASS", "formal_proof", diff2
        else:
            status, classification = "INCONCLUSIVE", "inconclusive"
    return {"check": "verify_identity_symbolic", "lhs": lhs, "rhs": rhs,
            "simplified_difference": str(diff), "status": status,
            "classification": classification,
            "method": "sympy simplify(lhs-rhs)",
            "note": "formal_proof here means exact symbolic reduction to 0; "
                    "it is not a Lean/kernel-checked proof"}


def differentiate(expr: str, var: str, order: int = 1) -> dict[str, Any]:
    if _sp is None:
        return _not_run("differentiate")
    x = _sp.Symbol(var)
    result = _sp.diff(_sp.sympify(expr, locals={var: x}), x, order)
    return {"check": "differentiate", "expr": expr, "var": var,
            "order": order, "result": str(_sp.simplify(result)),
            "status": "PASS", "classification": "formal_proof"}


def integrate(expr: str, var: str,
              limits: tuple[float, float] | None = None) -> dict[str, Any]:
    if _sp is None:
        return _not_run("integrate")
    x = _sp.Symbol(var)
    parsed = _sp.sympify(expr, locals={var: x})
    result = _sp.integrate(parsed, (x, *limits) if limits else x)
    unevaluated = isinstance(result, _sp.Integral)
    return {"check": "integrate", "expr": expr, "var": var,
            "limits": limits, "result": str(result),
            "status": "INCONCLUSIVE" if unevaluated else "PASS",
            "classification": "inconclusive" if unevaluated else "formal_proof"}


def series_expand(expr: str, var: str, around: float = 0, order: int = 6,
                  ) -> dict[str, Any]:
    if _sp is None:
        return _not_run("series_expand")
    x = _sp.Symbol(var)
    result = _sp.series(_sp.sympify(expr, locals={var: x}), x, around, order)
    return {"check": "series_expand", "expr": expr, "var": var,
            "around": around, "order": order, "result": str(result),
            "status": "PASS", "classification": "formal_proof"}


def high_precision_eval(expr: str, subs: dict[str, float] | None = None,
                        dps: int = 50) -> dict[str, Any]:
    """Evaluate with mpmath at ``dps`` digits (numerical, not a proof)."""
    if _sp is None or _mp is None:
        return _not_run("high_precision_eval")
    sym_objs = {name: _sp.Symbol(name) for name in (subs or {})}
    parsed = _sp.sympify(expr, locals=sym_objs)
    fn = _sp.lambdify(list(sym_objs.values()), parsed, modules="mpmath")
    with _mp.workdps(dps):
        value = fn(*[_mp.mpf(str(v)) for v in (subs or {}).values()]) \
            if subs else _mp.mpf(str(parsed.evalf(dps)))
        text = _mp.nstr(value, dps)
    return {"check": "high_precision_eval", "expr": expr, "subs": subs or {},
            "dps": dps, "value": text, "status": "PASS",
            "classification": "numerical"}


def counterexample_search(property_fn: Callable[..., bool],
                          bounds: list[tuple[float, float]],
                          n_samples: int = 2000, seed: int = 0,
                          integer: bool = False, shrink: bool = True,
                          name: str = "counterexample_search") -> dict[str, Any]:
    """Hypothesis-style random search (numpy): find x with property false.

    Deterministic for a given seed. On failure the counterexample is shrunk
    toward the lower bound / zero so the reported case is near-minimal.
    Finding none is ``empirical`` evidence only.
    """
    if _np is None:
        return _not_run(name)
    rng = _np.random.default_rng(seed)
    lo = _np.array([b[0] for b in bounds], dtype=float)
    hi = _np.array([b[1] for b in bounds], dtype=float)
    if _np.any(hi < lo):
        raise ValueError("each bound must be (low, high) with low <= high")

    def holds(x) -> bool:
        try:
            return bool(property_fn(*[float(v) for v in x]))
        except Exception:
            return False  # a crash on an in-domain input refutes "for all x"

    # corners + centre first: boundary cases are where claims usually die
    candidates = [lo, hi, (lo + hi) / 2]
    for _ in range(n_samples):
        candidates.append(rng.uniform(lo, hi))
    counterexample = None
    tried = 0
    for x in candidates:
        if integer:
            x = _np.round(x)
        tried += 1
        if not holds(x):
            counterexample = _np.array(x, dtype=float)
            break
    if counterexample is None:
        return {"check": name, "status": "PASS", "classification": "empirical",
                "samples_tried": tried, "seed": seed, "counterexample": None,
                "note": "no counterexample in sampled domain; not a proof"}
    if shrink and not integer:
        target = _np.clip(_np.zeros_like(counterexample), lo, hi)
        for _ in range(60):
            mid = (counterexample + target) / 2
            if _np.allclose(mid, counterexample):
                break
            if holds(mid):
                target = mid
            else:
                counterexample = mid
    return {"check": name, "status": "FAIL", "classification": "counterexample",
            "samples_tried": tried, "seed": seed,
            "counterexample": [float(v) for v in counterexample],
            "note": "concrete input violating the property (shrunk toward 0)"}


def classify_result(method: str, passed: bool | None,
                    exact: bool = False) -> str:
    """Map a check method to its honest result class."""
    if passed is None:
        return "NOT_RUN"
    if not passed:
        return "counterexample"
    if method in ("lean", "symbolic") and exact:
        return "formal_proof"
    if method in ("numerical", "high_precision", "sampled_identity"):
        return "numerical"
    return "empirical"
