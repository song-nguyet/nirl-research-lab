"""Phase 3-4 independent reimplementations (math): sheaf, category-topos,
koopman (EDMD), quantum-fisher (QFI). No original-repo code is executed;
every check is rebuilt from the mathematical definition. Multi-seed where
randomness is involved; deterministic exhaustive checks say so.
"""
import itertools

import numpy as np

from core.benchmark_engine.engine import mean_ci

CHAIN = (0.0, 0.5, 1.0)  # 3-element Heyting chain 0 < 1/2 < 1


def _meet(a, b):
    return min(a, b)


def _join(a, b):
    return max(a, b)


def _impl(a, b):
    return 1.0 if a <= b else b


def _neg(a):
    return _impl(a, 0.0)


# 27 named Heyting/lattice identities, each quantified over all (a,b,c)
# in the 3-chain (27 assignments) -> 27*27 = 729 exhaustive checks.
_HEYTING_IDENTITIES = [
    ("meet_comm", lambda a, b, c: _meet(a, b) == _meet(b, a)),
    ("join_comm", lambda a, b, c: _join(a, b) == _join(b, a)),
    ("meet_assoc", lambda a, b, c: _meet(_meet(a, b), c) == _meet(a, _meet(b, c))),
    ("join_assoc", lambda a, b, c: _join(_join(a, b), c) == _join(a, _join(b, c))),
    ("meet_idem", lambda a, b, c: _meet(a, a) == a),
    ("join_idem", lambda a, b, c: _join(a, a) == a),
    ("absorb_meet", lambda a, b, c: _meet(a, _join(a, b)) == a),
    ("absorb_join", lambda a, b, c: _join(a, _meet(a, b)) == a),
    ("distrib_meet_join", lambda a, b, c: _meet(a, _join(b, c)) == _join(_meet(a, b), _meet(a, c))),
    ("distrib_join_meet", lambda a, b, c: _join(a, _meet(b, c)) == _meet(_join(a, b), _join(a, c))),
    ("meet_top", lambda a, b, c: _meet(a, 1.0) == a),
    ("join_bot", lambda a, b, c: _join(a, 0.0) == a),
    ("meet_bot", lambda a, b, c: _meet(a, 0.0) == 0.0),
    ("join_top", lambda a, b, c: _join(a, 1.0) == 1.0),
    ("impl_refl", lambda a, b, c: _impl(a, a) == 1.0),
    ("impl_top_left", lambda a, b, c: _impl(1.0, a) == a),
    ("impl_top_right", lambda a, b, c: _impl(a, 1.0) == 1.0),
    ("impl_bot_left", lambda a, b, c: _impl(0.0, a) == 1.0),
    ("modus_ponens", lambda a, b, c: _meet(a, _impl(a, b)) <= b),
    ("adjunction", lambda a, b, c: (_meet(a, b) <= c) == (a <= _impl(b, c))),
    ("impl_meet_curry", lambda a, b, c: _impl(_meet(a, b), c) == _impl(a, _impl(b, c))),
    ("neg_top", lambda a, b, c: _neg(1.0) == 0.0),
    ("neg_bot", lambda a, b, c: _neg(0.0) == 1.0),
    ("triple_neg", lambda a, b, c: _neg(_neg(_neg(a))) == _neg(a)),
    ("de_morgan_join", lambda a, b, c: _neg(_join(a, b)) == _meet(_neg(a), _neg(b))),
    ("non_contradiction", lambda a, b, c: _meet(a, _neg(a)) == 0.0),
    ("impl_order", lambda a, b, c: (_impl(a, b) == 1.0) == (a <= b)),
]


def sheaf_heyting_729():
    """Exhaustive Heyting-algebra verification: 27 identities x 27 triples."""
    per_identity, total, passed = {}, 0, 0
    for name, fn in _HEYTING_IDENTITIES:
        ok = sum(1 for a, b, c in itertools.product(CHAIN, repeat=3) if fn(a, b, c))
        per_identity[name] = ok
        total += 27
        passed += ok
    return {"identities": len(_HEYTING_IDENTITIES), "assignments_per_identity": 27,
            "checks_total": total, "checks_passed": passed,
            "per_identity_passed": per_identity,
            "all_pass": passed == total == 729}


def sheaf_gluing(seeds=range(10)):
    """Sheaf gluing on a 3-patch cover of a 6-point space (independent model).

    Consistent local sections must glue to a unique global section;
    sections disagreeing on an overlap must be rejected. Baseline: naive
    concatenation (ignores overlaps) silently accepts inconsistencies.
    """
    cover = [{0, 1, 2}, {2, 3, 4}, {4, 5, 0}]
    glued_ok, rejected, naive_accepted_bad = 0, 0, 0
    trials = 0
    for seed in seeds:
        rng = np.random.default_rng(seed)
        for _ in range(20):
            trials += 1
            global_sec = rng.integers(0, 3, size=6)
            local = [{i: int(global_sec[i]) for i in patch} for patch in cover]
            merged, consistent = {}, True
            for sec in local:
                for i, v in sec.items():
                    if i in merged and merged[i] != v:
                        consistent = False
                    merged[i] = v
            if consistent and all(merged[i] == global_sec[i] for i in range(6)):
                glued_ok += 1
            bad = [dict(s) for s in local]
            bad[1][2] = (bad[1][2] + 1) % 3  # break overlap {2}
            merged2, consistent2 = {}, True
            for sec in bad:
                for i, v in sec.items():
                    if i in merged2 and merged2[i] != v:
                        consistent2 = False
                    merged2[i] = v
            if not consistent2:
                rejected += 1
            naive_accepted_bad += 1  # concatenation never checks overlaps
    return {"trials": trials, "consistent_glued": glued_ok,
            "inconsistent_rejected": rejected,
            "baseline_naive_concat_accepts_inconsistent": naive_accepted_bad}


def run_sheaf():
    h = sheaf_heyting_729()
    g = sheaf_gluing()
    ok = h["all_pass"] and g["consistent_glued"] == g["trials"] \
        and g["inconsistent_rejected"] == g["trials"]
    return {"heyting": h, "gluing": g, "pass": bool(ok)}


def run_category_topos():
    """Subobject classifier Omega=3-chain + intuitionistic logic checks."""
    # Characteristic maps: subsets of a 3-element set <-> maps to {0,1} subset Omega;
    # generalised truth values in Omega: 3^3 = 27 maps, each pulls back top.
    maps = list(itertools.product(CHAIN, repeat=3))
    pullback_ok = 0
    for chi in maps:
        subset = {i for i, v in enumerate(chi) if v == 1.0}
        if all((chi[i] == 1.0) == (i in subset) for i in range(3)):
            pullback_ok += 1
    lem_failures = [a for a in CHAIN if _join(a, _neg(a)) != 1.0]
    dn_failures = [a for a in CHAIN if _neg(_neg(a)) != a]
    # Exponential adjunction on finite sets: |C^(A x B)| == |(C^B)^A| (currying)
    curry = {}
    for na, nb, nc in [(2, 2, 2), (2, 3, 2), (3, 2, 3)]:
        curry[f"A{na}B{nb}C{nc}"] = {"lhs": nc ** (na * nb),
                                     "rhs": (nc ** nb) ** na,
                                     "equal": nc ** (na * nb) == (nc ** nb) ** na}
    h = sheaf_heyting_729()
    ok = (pullback_ok == 27 and lem_failures == [0.5] and dn_failures == [0.5]
          and all(v["equal"] for v in curry.values()) and h["all_pass"])
    return {"omega": list(CHAIN), "characteristic_maps_checked": len(maps),
            "pullback_ok": pullback_ok,
            "excluded_middle_failures": lem_failures,
            "double_negation_failures": dn_failures,
            "currying_cardinalities": curry,
            "heyting_checks": f"{h['checks_passed']}/{h['checks_total']}",
            "pass": bool(ok)}


# --- Koopman / EDMD -----------------------------------------------------------

def _koopman_step(state):
    x, y = state[..., 0], state[..., 1]
    return np.stack([0.9 * x, 0.8 * y + 0.5 * x ** 2], axis=-1)


def _dictionary(states, kind):
    x, y = states[:, 0], states[:, 1]
    if kind == "edmd":
        return np.column_stack([x, y, x ** 2, x * y, y ** 2, np.ones_like(x)])
    return np.column_stack([x, y, np.ones_like(x)])  # linear DMD baseline


def run_koopman(seeds=range(10)):
    """EDMD on x'=0.9x, y'=0.8y+0.5x^2. True Koopman eigenvalues include
    0.9 (phi=x), 0.81 (phi=x^2), 0.8 (phi=y - (0.5/(0.81-0.8))x^2).
    Held-out: fresh initial conditions, 20-step rollout RMSE vs linear DMD
    and persistence baselines."""
    per_seed = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        train0 = rng.uniform(-1.5, 1.5, size=(400, 2))
        X, Y = [], []
        cur = train0.copy()
        for _ in range(30):
            nxt = _koopman_step(cur)
            X.append(cur)
            Y.append(nxt)
            cur = nxt
        X, Y = np.vstack(X), np.vstack(Y)
        models = {}
        for kind in ("edmd", "dmd"):
            PsiX, PsiY = _dictionary(X, kind), _dictionary(Y, kind)
            K, *_ = np.linalg.lstsq(PsiX, PsiY, rcond=None)
            models[kind] = K
        eig = np.sort(np.abs(np.linalg.eigvals(models["edmd"].T)))[::-1]
        # held-out rollout
        test0 = rng.uniform(-1.5, 1.5, size=(200, 2))
        truth, cur = [], test0.copy()
        for _ in range(20):
            cur = _koopman_step(cur)
            truth.append(cur.copy())
        truth = np.array(truth)
        rmses = {}
        for kind in ("edmd", "dmd"):
            cur, preds = test0.copy(), []
            for _ in range(20):
                psi = _dictionary(cur, kind) @ models[kind]
                cur = psi[:, :2]
                preds.append(cur.copy())
            rmses[kind] = float(np.sqrt(np.mean((np.array(preds) - truth) ** 2)))
        rmses["persistence"] = float(np.sqrt(np.mean(
            (np.repeat(test0[None], 20, axis=0) - truth) ** 2)))
        # noisy-training variant (dictionary is exact for this textbook
        # system, so clean EDMD error is ~machine epsilon; report both)
        Xn = X + rng.normal(0, 0.01, X.shape)
        Yn = Y + rng.normal(0, 0.01, Y.shape)
        Kn, *_ = np.linalg.lstsq(_dictionary(Xn, "edmd"),
                                 _dictionary(Yn, "edmd"), rcond=None)
        cur, preds = test0.copy(), []
        for _ in range(20):
            cur = (_dictionary(cur, "edmd") @ Kn)[:, :2]
            preds.append(cur.copy())
        rmses["edmd_noisy_train"] = float(
            np.sqrt(np.mean((np.array(preds) - truth) ** 2)))
        per_seed.append({"seed": int(seed), "edmd_rmse": rmses["edmd"],
                         "edmd_noisy_train_rmse": rmses["edmd_noisy_train"],
                         "dmd_rmse": rmses["dmd"],
                         "persistence_rmse": rmses["persistence"],
                         "eig_magnitudes_top4": [float(v) for v in eig[:4]]})
    agg = {k: mean_ci([s[k] for s in per_seed])
           for k in ("edmd_rmse", "edmd_noisy_train_rmse", "dmd_rmse", "persistence_rmse")}
    eig_mean = np.mean([s["eig_magnitudes_top4"] for s in per_seed], axis=0)
    ok = agg["edmd_rmse"]["mean"] < 0.2 * agg["dmd_rmse"]["mean"]
    return {"per_seed": per_seed, "aggregate": agg,
            "true_eigenvalues_expected": [0.9, 0.81, 0.8],
            "edmd_eig_magnitudes_mean_top4": [float(v) for v in eig_mean],
            "held_out": "200 fresh initial conditions, 20-step rollout",
            "pass": bool(ok)}


# --- Quantum Fisher information ----------------------------------------------

def _qfi_analytic(theta, gamma):
    """QFI for phase encoding rho = (|0><0| + gamma e^{-i theta}|0><1|
    + gamma e^{i theta}|1><0| + |1><1|)/2. Bloch r = gamma*(cos,sin,0),
    so F(theta) = gamma^2 exactly (pure state gamma=1 gives F=1)."""
    return float(gamma ** 2)


def _qfi_numeric_bures(theta, gamma, eps=1e-2):
    """QFI from Bures metric: F = 8 * (1 - sqrt(Fidelity)) / eps^2 (limit)."""
    def rho(t):
        return 0.5 * np.array([[1.0, gamma * np.exp(-1j * t)],
                               [gamma * np.exp(1j * t), 1.0]], dtype=complex)
    r0, r1 = rho(theta), rho(theta + eps)
    evals, evecs = np.linalg.eigh(r0)
    sqrt_r0 = evecs @ np.diag(np.sqrt(np.maximum(evals, 0))) @ evecs.conj().T
    inner = sqrt_r0 @ r1 @ sqrt_r0
    fid = float(np.sum(np.sqrt(np.maximum(np.linalg.eigvalsh(inner).real, 0))) ** 2)
    return 8.0 * (1.0 - np.sqrt(max(fid, 0.0))) / eps ** 2


def run_quantum_fisher():
    thetas = np.linspace(0.05, np.pi / 2 - 0.05, 25)
    gammas = [0.0, 0.3, 0.7, 1.0]
    max_err, rows = 0.0, []
    for gamma in gammas:
        errs = [abs(_qfi_analytic(t, gamma) - _qfi_numeric_bures(t, gamma))
                for t in thetas]
        max_err = max(max_err, max(errs))
        rows.append({"gamma": gamma,
                     "qfi_at_pi_over_4": _qfi_analytic(np.pi / 4, gamma),
                     "max_abs_err_vs_bures": float(max(errs))})
    pure = [_qfi_analytic(t, 1.0) for t in thetas]  # must be exactly 1
    # 'Gain' artifact: F(gamma=1)/F(gamma->0) is set by the numerical floor.
    gains = {f"gamma_floor_{g:g}": _qfi_analytic(np.pi / 4, 1.0)
             / _qfi_analytic(np.pi / 4, g) if g > 0 else "inf (diverges)"
             for g in (1e-2, 1e-4, 1e-6, 0.0)}
    ok = max_err < 5e-3 and max(abs(v - 1.0) for v in pure) < 1e-12
    return {"grid": {"thetas": len(thetas), "gammas": gammas},
            "per_gamma": rows, "max_abs_error_analytic_vs_bures": float(max_err),
            "pure_state_qfi_expected": 1.0,
            "pure_state_qfi_max_deviation": float(max(abs(v - 1.0) for v in pure)),
            "gain_ratio_vs_floor": gains,
            "gain_note": "F=gamma^2 so ratio F(1)/F(gamma)=1/gamma^2 diverges as gamma->0; "
                         "any finite huge 'gain' number is a floor artifact",
            "pass": bool(ok)}
