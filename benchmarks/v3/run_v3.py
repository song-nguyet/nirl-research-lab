"""NIRL v3 benchmark/evidence-data runner.

Real-data experiments use ~/workspace/real_emb2000.npz (A, B: two embedding
spaces for the same 2000 words, d=384, unit-norm; MiniLM/BGE per prior round,
exact checkpoints unknown). Original neuralese repo code is NOT executed
(no Docker on this VM): original-path record is NOT_RUN, everything else is
an independent reimplementation / conventional-baseline comparison.

Writes evidence/raw_results/v3-results.json with ledger-ready experiment
records (prev_hash/record_hash/signature are added by the main ledger flow).
Run: OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python3 benchmarks/v3/run_v3.py
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "2")

import hashlib
import json
import math
import platform
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats import (achieved_power_paired, cohens_d, mean_ci,  # noqa: E402
                   required_n_paired, summarize, wilson_ci)
from benchmarks.neuralese_sdk import crypto_suite as cs  # noqa: E402

EMB_PATH = Path.home() / "workspace" / "real_emb2000.npz"
OUT_PATH = REPO / "evidence" / "raw_results" / "v3-results.json"
SEEDS = [0, 1, 2, 3, 4]
COMMAND = ("OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 "
           "python3 benchmarks/v3/run_v3.py")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float) and not math.isfinite(obj):
        return str(obj)  # "inf"/"nan" kept explicit, JSON stays valid
    return obj


def load_commits():
    scan = json.loads((REPO / "evidence/manifests/scan.json").read_text())
    return {s["repository"].split("/")[-1]: s["commit_sha"]
            for s in scan["scanned"]}


COMMITS = load_commits()
SOURCE_HASH = sha256_bytes(
    Path(__file__).read_bytes() +
    (Path(__file__).parent / "stats.py").read_bytes())
DATASET_HASH = sha256_file(EMB_PATH) if EMB_PATH.exists() else None


def record(experiment_id, claim_id, repository, raw_result, evidence_level,
           status, limitations, dataset_hash=DATASET_HASH, model_hash=None,
           seed=0):
    return sanitize({
        "experiment_id": experiment_id,
        "claim_id": claim_id,
        "repository": repository,
        "commit_sha": COMMITS.get(repository),
        "source_hash": SOURCE_HASH,
        "dataset_hash": dataset_hash,
        "model_hash": model_hash,
        "command": COMMAND,
        "random_seed": seed,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {"platform": platform.platform(),
                        "python": platform.python_version(),
                        "machine": platform.machine(),
                        "cpu_count": os.cpu_count(),
                        "threads_env": os.environ.get("OMP_NUM_THREADS"),
                        "docker": False},
        "hardware": platform.machine(),
        "software_versions": {"python": platform.python_version(),
                              "numpy": np.__version__},
        "raw_result": raw_result,
        "log_hash": None,
        "evidence_level": evidence_level,
        "status": status,
        "reviewer": "nirl-lab-v3-benchmarks",
        "limitations": limitations,
    })


def norm_rows(X):
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)


def split(seed, n, n_train):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(n)
    tr, te = idx[:n_train], idx[n_train:]
    assert len(set(tr.tolist()) & set(te.tolist())) == 0, "split leakage"
    return tr, te


def split_info(tr, te):
    return {"n_train": int(len(tr)), "n_test": int(len(te)),
            "disjoint": True,
            "train_idx_sha256": sha256_bytes(tr.astype(np.int64).tobytes()),
            "test_idx_sha256": sha256_bytes(te.astype(np.int64).tobytes())}


def retrieval_top1(queries, gallery):
    """Top-1 where query i's true match is gallery i."""
    sims = norm_rows(queries) @ norm_rows(gallery).T
    return float((np.argmax(sims, axis=1) == np.arange(len(queries))).mean())


def ridge_fit(X, Y, lam=1.0):
    d = X.shape[1]
    return np.linalg.solve(X.T @ X + lam * np.eye(d), X.T @ Y)


def procrustes_fit(X, Y):
    U, _, Vt = np.linalg.svd(X.T @ Y)
    return U @ Vt


def load_embeddings():
    d = np.load(EMB_PATH)
    A = d["A"].astype(np.float64)
    B = d["B"].astype(np.float64)
    words = [str(w) for w in d["words"]]
    model_hash = sha256_bytes(A.tobytes() + B.tobytes())
    return A, B, words, model_hash


# ---------------------------------------------------------------- Holo (a)
def exp_holo_alignment(A, B, model_hash):
    methods = ["procrustes", "identity", "random_rotation", "ridge"]
    per = {m: [] for m in methods}
    cos_true = {m: [] for m in methods}
    splits = []
    for seed in SEEDS:
        tr, te = split(seed, len(A), 1500)
        splits.append(split_info(tr, te))
        rng = np.random.default_rng(10_000 + seed)
        Q, _ = np.linalg.qr(rng.standard_normal((A.shape[1], A.shape[1])))
        maps = {"procrustes": procrustes_fit(A[tr], B[tr]),
                "identity": np.eye(A.shape[1]),
                "random_rotation": Q,
                "ridge": ridge_fit(A[tr], B[tr], lam=1.0)}
        for m, W in maps.items():
            Qry = A[te] @ W
            per[m].append(retrieval_top1(Qry, B[te]))
            cos_true[m].append(float(np.sum(norm_rows(Qry) *
                                            norm_rows(B[te]), axis=1).mean()))
    diff_id = [p - i for p, i in zip(per["procrustes"], per["identity"])]
    diff_ridge = [p - r for p, r in zip(per["procrustes"], per["ridge"])]
    raw = {
        "task": "anchor alignment A->B, 1500 train anchors / 500 held-out "
                "test, Top-1 retrieval against 500-item test gallery",
        "criterion": "Procrustes mean Top-1 > identity and > random rotation, "
                     "paired 95% CI of (procrustes-identity) above 0",
        "seeds": SEEDS, "splits": splits,
        "top1": {m: summarize(per[m]) for m in methods},
        "mean_cosine_to_true": {m: summarize(cos_true[m]) for m in methods},
        "baselines": {"identity_no_alignment": summarize(per["identity"]),
                      "random_rotation_negative_control":
                          summarize(per["random_rotation"]),
                      "ridge_conventional": summarize(per["ridge"])},
        "paired_diff_procrustes_minus_identity": summarize(diff_id),
        "paired_diff_procrustes_minus_ridge": summarize(diff_ridge),
        "effect_size_cohens_dz_vs_identity":
            cohens_d(per["procrustes"], per["identity"], paired=True),
        "effect_size_cohens_dz_vs_ridge":
            cohens_d(per["procrustes"], per["ridge"], paired=True),
        "chance_top1": 1.0 / 500,
    }
    ok = (raw["top1"]["procrustes"]["mean"] > raw["top1"]["identity"]["mean"]
          and raw["paired_diff_procrustes_minus_identity"]["ci95_low"] > 0
          and raw["top1"]["procrustes"]["mean"] >
          raw["top1"]["random_rotation"]["mean"])
    return record(
        "v3-holo-anchor-alignment-e2", None, "holoneuralese", raw, "E2",
        "PASS" if ok else "FAIL",
        "E2 real-data: real embedding pair (MiniLM/BGE per prior round, exact "
        "checkpoints unknown, model_hash = hash of the two matrices). No "
        "registry claim covers anchor alignment directly (claim_id null); "
        "identity baseline is already strong, so the two spaces are largely "
        "pre-aligned and this does not show alignment of arbitrary model "
        "pairs. Independent reimplementation, original code not run.",
        model_hash=model_hash)


# ---------------------------------------------------------------- Holo (b)
def _hrr_capacity(codebook, K, seed, bundles=16):
    """Bind K role/filler pairs per bundle (circular convolution), unbind,
    cleanup Top-1 against codebook. Returns per-query accuracy."""
    rng = np.random.default_rng(seed)
    d = codebook.shape[1]
    roles = norm_rows(rng.standard_normal((bundles, K, d)))
    filler_idx = np.array([rng.choice(len(codebook), size=K, replace=False)
                           for _ in range(bundles)])
    fillers = codebook[filler_idx]                       # (b,K,d)
    bound = np.fft.irfft(np.fft.rfft(roles, axis=2) *
                         np.fft.rfft(fillers, axis=2), n=d, axis=2)
    bundle = bound.sum(axis=1)                           # (b,d)
    inv_roles = np.concatenate([roles[:, :, :1],
                                roles[:, :, :0:-1]], axis=2)  # involution
    recovered = np.fft.irfft(
        np.fft.rfft(bundle, axis=1)[:, None, :] *
        np.fft.rfft(inv_roles, axis=2), n=d, axis=2)     # (b,K,d)
    sims = norm_rows(recovered.reshape(-1, d)) @ norm_rows(codebook).T
    pred = np.argmax(sims, axis=1).reshape(bundles, K)
    return float((pred == filler_idx).mean())


def exp_holo_hrr(A, model_hash):
    codebook = norm_rows(A[:500])
    Ks = [8, 16, 18, 24, 32, 48, 64]
    real = {K: [] for K in Ks}
    gauss = {K: [] for K in Ks}
    for seed in SEEDS:
        rng = np.random.default_rng(20_000 + seed)
        gbook = norm_rows(rng.standard_normal((500, A.shape[1])))
        for K in Ks:
            real[K].append(_hrr_capacity(codebook, K, 30_000 + seed))
            gauss[K].append(_hrr_capacity(gbook, K, 30_000 + seed))
    raw = {
        "task": "HRR binding/unbinding capacity, d=384, codebook 500, "
                "16 bundles/seed, cleanup Top-1",
        "criterion": "scaled claim check: Top-1 >= 0.95 at K=18 (~d/21, "
                     "scaling the registry claim d=1024,K=48)",
        "seeds": SEEDS, "d": int(A.shape[1]),
        "top1_real_vectors": {str(K): summarize(real[K]) for K in Ks},
        "baselines": {"gaussian_filler_codebook":
                      {str(K): summarize(gauss[K]) for K in Ks}},
        "effect_size_cohens_dz_real_vs_gaussian_at_K18":
            cohens_d(real[18], gauss[18], paired=True),
        "chance_top1": 1.0 / 500,
    }
    ok = raw["top1_real_vectors"]["18"]["mean"] >= 0.95
    return record(
        "v3-holo-hrr-capacity-real-e2", "HOLO-CAPACITY", "holoneuralese",
        raw, "E2", "PASS" if ok else "FAIL",
        "E2 for the vectors (real embeddings) but composition is synthetic "
        "HRR; registry claim is d=1024,K=48, here d=384 with K scaled to "
        "d/21=18, so PASS/FAIL is against the scaled criterion only, not a "
        "direct replication. Roles are random unit Gaussian vectors. "
        "Independent reimplementation, original code not run.",
        model_hash=model_hash)


# ------------------------------------------------------------------- JEPA
def _pendulum(rng, n_traj, T, dt=0.05):
    """Damped pendulum, RK4. Returns obs (n_traj,T,3)=[sin,cos,omega/3]."""
    theta = rng.uniform(-2.5, 2.5, n_traj)
    omega = rng.uniform(-2.0, 2.0, n_traj)
    out = np.empty((n_traj, T, 3))
    def deriv(th, om):
        return om, -9.81 * np.sin(th) - 0.1 * om
    for t in range(T):
        out[:, t] = np.stack([np.sin(theta), np.cos(theta), omega / 3], 1)
        k1 = deriv(theta, omega)
        k2 = deriv(theta + dt / 2 * k1[0], omega + dt / 2 * k1[1])
        k3 = deriv(theta + dt / 2 * k2[0], omega + dt / 2 * k2[1])
        k4 = deriv(theta + dt * k3[0], omega + dt * k3[1])
        theta = theta + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        omega = omega + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
    return out


def _mlp_predictor_fit(X, Y, seed, hidden=64, epochs=60, lr=0.05, bs=512):
    rng = np.random.default_rng(seed)
    d_in, d_out = X.shape[1], Y.shape[1]
    W1 = rng.standard_normal((d_in, hidden)) * math.sqrt(2 / d_in)
    b1 = np.zeros(hidden)
    W2 = rng.standard_normal((hidden, d_out)) * math.sqrt(2 / hidden)
    b2 = np.zeros(d_out)
    for _ in range(epochs):
        idx = rng.permutation(len(X))
        for i in range(0, len(X), bs):
            j = idx[i:i + bs]
            xb, yb = X[j], Y[j]
            h = np.tanh(xb @ W1 + b1)
            pred = h @ W2 + b2
            g = 2 * (pred - yb) / len(j)
            gW2, gb2 = h.T @ g, g.sum(0)
            gh = (g @ W2.T) * (1 - h ** 2)
            W1 -= lr * (xb.T @ gh); b1 -= lr * gh.sum(0)
            W2 -= lr * gW2; b2 -= lr * gb2
    return lambda Z: np.tanh(Z @ W1 + b1) @ W2 + b2


def _sj1_check(seed):
    """Whitened optimal-linear-predictor singular values vs canonical
    correlations on linear-Gaussian dynamics. Population identity is a
    mathematical tautology under these definitions; the finite-sample ridge
    predictor version measures estimation error."""
    rng = np.random.default_rng(40_000 + seed)
    d = 16
    M = rng.standard_normal((d, d))
    M *= 0.9 / max(abs(np.linalg.eigvals(M)))     # stable dynamics
    n = 20000
    Z = rng.standard_normal((n, d))
    Z2 = Z @ M.T + 0.5 * rng.standard_normal((n, d))
    Cxx = np.cov(Z.T); Cyy = np.cov(Z2.T); Cyx = np.cov(Z2.T, Z.T)[:d, d:]

    def inv_sqrt(C):
        w, V = np.linalg.eigh(C)
        return V @ np.diag(1 / np.sqrt(np.maximum(w, 1e-12))) @ V.T
    whitened = inv_sqrt(Cyy) @ Cyx @ inv_sqrt(Cxx)
    sv = np.linalg.svd(whitened, compute_uv=False)
    # Canonical correlations via QR of centred data (independent route).
    Qx, _ = np.linalg.qr(Z - Z.mean(0))
    Qy, _ = np.linalg.qr(Z2 - Z2.mean(0))
    cca = np.linalg.svd(Qy.T @ Qx, compute_uv=False)
    # Finite-sample ridge predictor, whitened with sample covariances.
    W = ridge_fit(Z[:2000], Z2[:2000], lam=1.0)   # maps z -> z'
    sv_ridge = np.linalg.svd(inv_sqrt(Cyy) @ W.T @ Cxx @ inv_sqrt(Cxx),
                             compute_uv=False)
    rel = lambda a, b: float(np.linalg.norm(a - b) / np.linalg.norm(b))
    return {"rel_err_population_identity": rel(sv, cca),
            "rel_err_finite_sample_ridge": rel(sv_ridge, cca),
            "top_canonical_correlation": float(cca[0])}


def exp_jepa():
    sj1 = [_sj1_check(s) for s in SEEDS]
    methods = ["jepa_linear_predictor", "mlp_predictor", "persistence"]
    mse1 = {m: [] for m in methods}
    mse10 = {m: [] for m in methods}
    for seed in SEEDS:
        rng = np.random.default_rng(50_000 + seed)
        train = _pendulum(rng, 200, 200)
        test = _pendulum(rng, 50, 200)            # held-out trajectories/ICs
        enc = rng.standard_normal((3, 16)) / math.sqrt(3)
        encode = lambda X: np.tanh(X @ enc)       # fixed random encoder
        ztr, zte = encode(train), encode(test)
        Xtr = ztr[:, :-1].reshape(-1, 16); Ytr = ztr[:, 1:].reshape(-1, 16)
        W = ridge_fit(Xtr, Ytr, lam=1.0)
        mlp = _mlp_predictor_fit(Xtr, Ytr, seed)
        predictors = {"jepa_linear_predictor": lambda Z: Z @ W,
                      "mlp_predictor": mlp,
                      "persistence": lambda Z: Z}
        var = float(zte.var())
        for m, f in predictors.items():
            pred1 = f(zte[:, :-1].reshape(-1, 16))
            mse1[m].append(float(np.mean((pred1 -
                                          zte[:, 1:].reshape(-1, 16)) ** 2)
                                 / var))
            z = zte[:, 0].copy()
            for _ in range(10):
                z = f(z)
            mse10[m].append(float(np.mean((z - zte[:, 10]) ** 2) / var))
    d_persist = cohens_d(mse1["persistence"], mse1["jepa_linear_predictor"],
                         paired=True)
    raw = {
        "task": "synthetic damped pendulum; fixed random tanh encoder "
                "(3->16), latent next-step prediction, held-out trajectories "
                "(disjoint initial conditions), 200 train / 50 test traj",
        "criterion": "SJ-1 finite-sample rel err < 0.10 AND linear latent "
                     "predictor 1-step normalised MSE below persistence "
                     "(paired CI of difference above 0)",
        "seeds": SEEDS,
        "sj1_whitened_predictor_vs_canonical_correlations": {
            "rel_err_population_identity":
                summarize([r["rel_err_population_identity"] for r in sj1]),
            "rel_err_finite_sample_ridge_n2000":
                summarize([r["rel_err_finite_sample_ridge"] for r in sj1]),
            "note": "population identity is tautological when the predictor "
                    "is the optimal linear predictor; finite-sample version "
                    "measures estimation error only"},
        "heldout_latent_mse_over_variance_1step":
            {m: summarize(mse1[m]) for m in methods},
        "heldout_latent_mse_over_variance_10step_rollout":
            {m: summarize(mse10[m]) for m in methods},
        "baselines": {"mlp_predictor": summarize(mse1["mlp_predictor"]),
                      "trivial_persistence": summarize(mse1["persistence"])},
        "paired_diff_persistence_minus_linear_1step":
            summarize([p - l for p, l in zip(mse1["persistence"],
                                             mse1["jepa_linear_predictor"])]),
        "effect_size_cohens_dz_linear_vs_persistence": d_persist,
        "effect_size_cohens_dz_linear_vs_mlp":
            cohens_d(mse1["mlp_predictor"], mse1["jepa_linear_predictor"],
                     paired=True),
        "power_analysis": {
            "n_seeds": len(SEEDS),
            "achieved_power_at_observed_dz":
                achieved_power_paired(d_persist, len(SEEDS)),
            "required_n_pairs_for_80pct_power_at_observed_dz":
                required_n_paired(d_persist),
            "note": "normal approximation, alpha=0.05 two-sided; post-hoc "
                    "power at observed effect is descriptive only"},
    }
    ok = (raw["sj1_whitened_predictor_vs_canonical_correlations"]
          ["rel_err_finite_sample_ridge_n2000"]["mean"] < 0.10
          and raw["paired_diff_persistence_minus_linear_1step"]
          ["ci95_low"] > 0)
    return record(
        "v3-jepa-heldout-synthetic-e1", "JEPA-SJ1-SJ3", "jepa-neuralese",
        raw, "E1", "PASS" if ok else "FAIL",
        "E1 synthetic only (pendulum + linear-Gaussian); statistical rigor "
        "(multi-seed CI/effect/power) does not raise the evidence level for "
        "the scientific claim. Encoder is a fixed random projection, not a "
        "trained JEPA encoder; SJ-3 EDMD equivalence and SJ-5 planning are "
        "not tested here. Independent reimplementation, original code not "
        "run.", dataset_hash=None,
        model_hash=sha256_bytes(b"pendulum-rk4+random-tanh-encoder-3x16"))


# -------------------------------------------------------------------- JKO
def _infonce_bridge(Atr, Btr, seed, epochs=25, bs=256, lr=0.05, tau=0.07):
    """Linear bridge W trained with symmetric InfoNCE (numpy SGD)."""
    rng = np.random.default_rng(seed)
    d = Atr.shape[1]
    W = np.eye(d) + 0.01 * rng.standard_normal((d, d))
    Bn = norm_rows(Btr)
    for _ in range(epochs):
        idx = rng.permutation(len(Atr))
        for i in range(0, len(Atr), bs):
            j = idx[i:i + bs]
            X, Y = Atr[j], Bn[j]
            P = X @ W
            Pn = norm_rows(P)
            logits = Pn @ Y.T / tau
            logits -= logits.max(axis=1, keepdims=True)
            e = np.exp(logits)
            prob = e / e.sum(axis=1, keepdims=True)
            glogits = (prob - np.eye(len(j))) / len(j)
            gPn = glogits @ Y / tau
            # symmetric term (B->A direction through same W)
            logits2 = Y @ Pn.T / tau
            logits2 -= logits2.max(axis=1, keepdims=True)
            e2 = np.exp(logits2)
            prob2 = e2 / e2.sum(axis=1, keepdims=True)
            glogits2 = (prob2 - np.eye(len(j))) / len(j)
            gPn = gPn + glogits2.T @ Y / tau
            norms = np.maximum(np.linalg.norm(P, axis=1, keepdims=True), 1e-12)
            gP = (gPn - Pn * np.sum(gPn * Pn, axis=1, keepdims=True)) / norms
            W -= lr * (X.T @ gP)
    return W


def exp_jko(A, B, model_hash):
    methods = ["ridge_bridge", "infonce_bridge", "identity",
               "shuffled_anchor_ridge"]
    per = {m: [] for m in methods}
    splits = []
    for seed in SEEDS:
        tr, te = split(seed, len(A), 1500)
        splits.append(split_info(tr, te))
        rng = np.random.default_rng(60_000 + seed)
        shuffled = rng.permutation(tr)
        maps = {"ridge_bridge": ridge_fit(A[tr], B[tr], lam=1.0),
                "infonce_bridge": _infonce_bridge(A[tr], B[tr], seed),
                "identity": np.eye(A.shape[1]),
                "shuffled_anchor_ridge": ridge_fit(A[tr], B[shuffled],
                                                   lam=1.0)}
        for m, W in maps.items():
            per[m].append(retrieval_top1(A[te] @ W, B[te]))
    best = max(per["ridge_bridge"], per["infonce_bridge"],
               key=lambda v: float(np.mean(v)))
    raw = {
        "task": "A->B bridge, 1500 train anchors / 500 held-out test, "
                "Top-1 retrieval against 500-item test gallery",
        "criterion": "best bridge mean Top-1 >= 0.95 held-out and above "
                     "identity and shuffled-anchor negative control",
        "registry_claim_threshold_top1": 0.9975,
        "claim_threshold_met_by_best_bridge":
            bool(float(np.mean(best)) >= 0.9975),
        "seeds": SEEDS, "splits": splits,
        "top1": {m: summarize(per[m]) for m in methods},
        "baselines": {"identity": summarize(per["identity"]),
                      "direct_ridge": summarize(per["ridge_bridge"]),
                      "shuffled_anchor_negative_control":
                          summarize(per["shuffled_anchor_ridge"])},
        "effect_size_cohens_dz_ridge_vs_identity":
            cohens_d(per["ridge_bridge"], per["identity"], paired=True),
        "effect_size_cohens_dz_infonce_vs_ridge":
            cohens_d(per["infonce_bridge"], per["ridge_bridge"], paired=True),
        "chance_top1": 1.0 / 500,
    }
    ok = (float(np.mean(best)) >= 0.95
          and float(np.mean(best)) > float(np.mean(per["identity"]))
          and float(np.mean(best)) >
          float(np.mean(per["shuffled_anchor_ridge"])))
    return record(
        "v3-jko-bridge-heldout-e2", "JKO-BRIDGE-TOP1", "jko-neuralese",
        raw, "E2", "PASS" if ok else "FAIL",
        "E2 real-data but a different model pair than the registry claim "
        "(99.75% across 3 LLMs): PASS/FAIL is against the operational "
        "criterion above; claim_threshold_met_by_best_bridge records the "
        "99.75% comparison separately. Identity baseline is already strong "
        "(spaces largely pre-aligned). Exact embedding checkpoints unknown. "
        "Independent reimplementation, original code not run.",
        model_hash=model_hash)


# -------------------------------------------------------------------- NTP
def exp_ntp_rfc():
    r7748 = cs.test_rfc7748()
    r8439 = cs.test_rfc8439()
    r5869 = cs.test_rfc5869()
    # RFC 5869 test case 2 (SHA-256, long inputs).
    okm2 = cs.hkdf(bytes(range(0x00, 0x50)), bytes(range(0x60, 0xb0)),
                   bytes(range(0xb0, 0x100)), 82).hex()
    # AEAD tamper negative control: every single-bit flip of ct+tag rejected.
    key, nonce = bytes(range(32)), bytes(range(12))
    ct, tag = cs.aead_encrypt(key, nonce, b"x" * 16, aad=b"h" * 44)
    flips = rejected = 0
    for blob_i in range(2):
        for byte_i in range(16):
            for bit in range(8):
                c, t = bytearray(ct), bytearray(tag)
                (c if blob_i == 0 else t)[byte_i] ^= (1 << bit)
                flips += 1
                try:
                    cs.aead_decrypt(key, nonce, bytes(c), bytes(t),
                                    aad=b"h" * 44)
                except ValueError:
                    rejected += 1
    checks = {"rfc7748_vector1_ok":
              r7748["vector1"] == "c3da55379de9c6908e94ea4df28d084f32eccf034"
                                  "91c71f754b4075577a28552",
              "rfc7748_alice_pub_ok": r7748["alice_pub_ok"],
              "rfc7748_dh_symmetry_ok": r7748["dh_symmetry_ok"],
              "rfc8439_tag_ok": r8439["tag_ok"],
              "rfc8439_ct_prefix_ok": r8439["ct_prefix_ok"],
              "rfc8439_roundtrip_ok": r8439["roundtrip_ok"],
              "rfc5869_case1_ok": r5869["okm_ok"],
              "rfc5869_case2_prefix_ok": okm2.startswith(
                  "b11e398dc80327a1c8e7f78c596a49344f01")}
    raw = {"task": "RFC 7748/8439/5869 vectors via independent "
                   "reimplementation in benchmarks/neuralese_sdk "
                   "(cryptography library not installed on this VM)",
           "criterion": "all RFC vectors match and all ct/tag bit flips "
                        "rejected",
           "checks": checks,
           "rfc5869_case2_okm_prefix": okm2[:40],
           "baselines": {"aead_tamper_negative_control":
                         {"bit_flips": flips, "rejected": rejected,
                          "wilson_rejection_rate": wilson_ci(rejected,
                                                             flips)}},
           "constant_time": False}
    ok = all(checks.values()) and rejected == flips
    return record(
        "v3-ntp-rfc-vectors-e1", "SDK-CRYPTO-RFC", "neuralese-sdk", raw,
        "E1", "PASS" if ok else "FAIL",
        "E1 reimplementation correctness only: pure-Python, not "
        "constant-time, not the original code path (original-path NOT_RUN, "
        "separate record). Passing RFC vectors says nothing about protocol "
        "authentication defaults.",
        dataset_hash=None,
        model_hash=sha256_bytes(b"rfc7748+rfc8439+rfc5869-vectors"))


# 76-byte frame per audits/neuralese-sdk.md: 44-byte plaintext header (AAD)
# + 16-byte ciphertext + 16-byte Poly1305 tag. Exact field layout below is
# our assumption from the audit description, not the original spec.
_FRAME = struct.Struct("<HH6sI8s8s12sH")   # sid, epoch, seq48, basis,
#                                            phase_commit, witness, nonce, ver
assert _FRAME.size == 44


def _frame_pack(key, seq, payload16, session_id=1, epoch=0):
    header = _FRAME.pack(session_id, epoch, seq.to_bytes(6, "little"), 0,
                         b"\x00" * 8, b"\x00" * 8,
                         seq.to_bytes(12, "little"), 4)
    ct, tag = cs.aead_encrypt(key, seq.to_bytes(12, "little"), payload16,
                              aad=header)
    return header + ct + tag


def _frame_parse(key, blob):
    """Returns payload or raises ValueError on any invalid frame."""
    if len(blob) != 76:
        raise ValueError("bad length")
    header, ct, tag = blob[:44], blob[44:60], blob[60:]
    _sid, _epoch, seq_b, _basis, _pc, _wit, nonce, ver = \
        _FRAME.unpack(header)
    if ver != 4:
        raise ValueError("bad version")
    if nonce != int.from_bytes(seq_b, "little").to_bytes(12, "little"):
        raise ValueError("nonce/seq mismatch")
    return cs.aead_decrypt(key, nonce, ct, tag, aad=header)


def exp_ntp_protocol():
    rng = np.random.default_rng(0)
    mitm = cs.test_mitm_unauthenticated_handshake()
    replay = cs.test_replay_window()
    nonce_reuse = cs.test_nonce_reuse_leak()
    # Nonce lifecycle: counter reset after restart with same key reproduces
    # byte-identical frames (deterministic seq-derived nonce).
    key = bytes(rng.integers(0, 256, 32, dtype=np.uint8))
    f1 = _frame_pack(key, 7, b"p" * 16)
    f2 = _frame_pack(key, 7, b"p" * 16)   # simulated restart, counter lost
    # Parser fuzzing: random blobs + mutated valid frames.
    import random as _random
    frng = _random.Random(0)
    fuzz = {"random_cases": 2000, "random_accepted": 0,
            "mutated_cases": 2000, "mutated_accepted": 0, "crashes": 0}
    for _ in range(fuzz["random_cases"]):
        blob = bytes(frng.randrange(256)
                     for _ in range(frng.randrange(0, 129)))
        try:
            _frame_parse(key, blob)
            fuzz["random_accepted"] += 1
        except ValueError:
            pass
        except Exception:
            fuzz["crashes"] += 1
    valid = _frame_pack(key, 3, b"q" * 16)
    for _ in range(fuzz["mutated_cases"]):
        blob = bytearray(valid)
        for pos in frng.sample(range(76), frng.randrange(1, 4)):
            blob[pos] ^= 1 << frng.randrange(8)  # distinct positions
        try:
            _frame_parse(key, bytes(blob))
            fuzz["mutated_accepted"] += 1
        except ValueError:
            pass
        except Exception:
            fuzz["crashes"] += 1
    raw = {
        "task": "protocol simulation (not original code): unauthenticated-"
                "handshake MITM, replay window, nonce-reuse XOR leak, "
                "counter-reset frame reproduction, 76-byte frame parser "
                "fuzzing",
        "criterion": "registry claim 'authenticated by default' holds only "
                     "if unauthenticated MITM fails",
        "mitm": mitm, "replay_window": replay,
        "nonce_reuse": nonce_reuse,
        "counter_reset_identical_frame": bool(f1 == f2),
        "parser_fuzz": fuzz,
        "baselines": {"psk_transcript_mac_control":
                      {"blocks_mitm":
                       mitm["psk_transcript_mac_blocks_mitm"]},
                      "valid_frame_accepted":
                      bool(_frame_parse(key, valid) == b"q" * 16)},
    }
    claim_holds = not mitm["mitm_succeeds_without_auth"]
    return record(
        "v3-ntp-protocol-sim-e1", "SDK-AUTH-DEFAULT", "neuralese-sdk", raw,
        "E1", "PASS" if claim_holds else "FAIL",
        "E1 simulation of the behaviour described in audits/neuralese-sdk.md "
        "(F-01/F-02), not the original code: FAIL means the simulated "
        "unauthenticated default admits MITM, consistent with the audit; it "
        "is not a fresh execution of the original handshake. Frame field "
        "layout is assumed from the audit (44B header AAD + 16B ct + 16B "
        "tag); fuzz results cover our parser, not the original parser.",
        dataset_hash=None,
        model_hash=sha256_bytes(b"ntp04-simulated-from-audit-description"))


def exp_ntp_original_not_run():
    raw = {"task": "execute original neuralese-sdk code path",
           "criterion": "n/a",
           "reason": "no Docker on this VM; original repo code is read-only "
                     "and must not run outside a sandbox",
           "baselines": {}}
    return record(
        "v3-ntp-original-path-not-run", "SDK-CRYPTO-RFC", "neuralese-sdk",
        raw, "E0", "NOT_RUN",
        "Original-path NOT_RUN: no Docker/sandbox available on this VM, so "
        "the original code was not executed. E1 reimplementation records "
        "are separate and must not be read as original-code evidence.",
        dataset_hash=None, model_hash=None)


# -------------------------------------------------------------------- UCB
def _gram_attack_top1(observed, dictionary):
    """Match rows by Gram-profile correlation (rotation-invariant).
    Diagonal is zeroed first: the unit diagonal would otherwise leak the
    row index as a spike at the matching coordinate."""
    Go = norm_rows(observed) @ norm_rows(observed).T
    Gd = norm_rows(dictionary) @ norm_rows(dictionary).T
    np.fill_diagonal(Go, 0.0)
    np.fill_diagonal(Gd, 0.0)
    Go_c = Go - Go.mean(axis=1, keepdims=True)
    Gd_c = Gd - Gd.mean(axis=1, keepdims=True)
    sims = norm_rows(Go_c) @ norm_rows(Gd_c).T
    return float((np.argmax(sims, axis=1) ==
                  np.arange(len(observed))).mean())


def _nn_top1(queries, dictionary, true_idx):
    sims = norm_rows(queries) @ norm_rows(dictionary).T
    return float((np.argmax(sims, axis=1) == true_idx).mean())


def exp_ucb(A, model_hash):
    X = norm_rows(A[:500])
    n, d = X.shape
    gram_rot, known10, known50, cross, key_reuse, fresh_direct = \
        [], [], [], [], [], []
    noise_sigmas = [0.0, 0.01, 0.03, 0.1, 0.3, 1.0]
    noise_top1 = {s: [] for s in noise_sigmas}
    noise_util = {s: [] for s in noise_sigmas}
    for seed in SEEDS:
        rng = np.random.default_rng(70_000 + seed)
        R, _ = np.linalg.qr(rng.standard_normal((d, d)))
        R2, _ = np.linalg.qr(rng.standard_normal((d, d)))
        Y = X @ R
        gram_rot.append(_gram_attack_top1(Y, X))
        for k, acc in ((10, known10), (50, known50)):
            known = rng.choice(n, size=k, replace=False)
            rest = np.setdiff1d(np.arange(n), known)
            R_est = procrustes_fit(X[known], Y[known])
            acc.append(_nn_top1(Y[rest] @ R_est.T, X, rest))
        perm = rng.permutation(n)
        # Cross-session: same tokens, fresh rotation, shuffled order.
        # Attacker does not know the order, so profiles are sorted
        # (order-invariant) before matching; diagonal zeroed as above.
        Y2 = X[perm] @ R2
        Go = norm_rows(Y2) @ norm_rows(Y2).T
        Gd = norm_rows(X) @ norm_rows(X).T
        np.fill_diagonal(Go, 0.0)
        np.fill_diagonal(Gd, 0.0)
        Go_s = np.sort(Go, axis=1)[:, ::-1]
        Gd_s = np.sort(Gd, axis=1)[:, ::-1]
        sims = norm_rows(Go_s - Go_s.mean(1, keepdims=True)) @ \
            norm_rows(Gd_s - Gd_s.mean(1, keepdims=True)).T
        cross.append(float((np.argmax(sims, axis=1) == perm).mean()))
        # Key reuse: same rotation both sessions -> direct NN linking.
        key_reuse.append(_nn_top1(X[perm] @ R, Y, perm))
        fresh_direct.append(_nn_top1(Y2, Y, perm))
        for s in noise_sigmas:
            g = norm_rows(rng.standard_normal((n, d)))
            Yn = norm_rows(Y + s * g)
            noise_top1[s].append(_gram_attack_top1(Yn, X))
            noise_util[s].append(float(np.sum(Yn * norm_rows(Y),
                                              axis=1).mean()))
    # Adaptive chosen-plaintext vs random known-pair selection (budget 50).
    adapt, rand_sel = [], []
    for seed in SEEDS:
        rng = np.random.default_rng(80_000 + seed)
        R, _ = np.linalg.qr(rng.standard_normal((d, d)))
        Y = X @ R
        for mode, acc in (("adaptive", adapt), ("random", rand_sel)):
            known = list(rng.choice(n, size=5, replace=False))
            while len(known) < 50:
                rest = np.setdiff1d(np.arange(n), known)
                R_est = procrustes_fit(X[known], Y[known])
                sims = norm_rows(Y[rest] @ R_est.T) @ X.T
                if mode == "adaptive":
                    top2 = np.partition(sims, -2, axis=1)[:, -2:]
                    margin = top2[:, 1] - top2[:, 0]
                    known.append(int(rest[np.argmin(margin)]))
                else:
                    known.append(int(rng.choice(rest)))
            rest = np.setdiff1d(np.arange(n), known)
            R_est = procrustes_fit(X[known], Y[known])
            acc.append(_nn_top1(Y[rest] @ R_est.T, X, rest))
    # Redaction: project out top-32 PCs, then rotate; and zero half the
    # highest-variance coordinates.
    _, _, Vt = np.linalg.svd(X - X.mean(0), full_matrices=False)
    X_red = norm_rows(X - (X @ Vt[:32].T) @ Vt[:32])
    rng = np.random.default_rng(90_000)
    R, _ = np.linalg.qr(rng.standard_normal((d, d)))
    coord_keep = np.argsort(X.var(axis=0))[: d // 2]
    X_coord = np.zeros_like(X); X_coord[:, coord_keep] = X[:, coord_keep]
    X_coord = norm_rows(X_coord)
    redaction = {
        "project_out_top32_pcs": {
            "gram_attack_top1": _gram_attack_top1(X_red @ R, X),
            "utility_cosine_to_original":
                float(np.sum(X_red * X, axis=1).mean())},
        "zero_top_half_variance_coords": {
            "gram_attack_top1": _gram_attack_top1(X_coord @ R, X),
            "utility_cosine_to_original":
                float(np.sum(X_coord * X, axis=1).mean())}}
    # Metadata: norms only (all unit-norm before protection).
    norms = np.linalg.norm(A[:500], axis=1)
    metadata = {"norm_mean": float(norms.mean()),
                "norm_std": float(norms.std()),
                "note": "unit-norm embeddings: norm metadata carries ~no "
                        "identity signal; timing/length metadata not "
                        "available in this dataset"}
    shuffled_control = _gram_attack_top1(X @ R, X[rng.permutation(n)])
    protection_ok = any(
        float(np.mean(noise_util[s])) >= 0.9
        and float(np.mean(noise_top1[s])) <= 0.05 for s in noise_sigmas)
    raw = {
        "task": "privacy attacks on rotation(+noise/redaction) protection, "
                "real embeddings subset n=500, d=384",
        "criterion": "protection holds only if some noise level keeps "
                     "utility cosine >= 0.9 while Gram dictionary attack "
                     "Top-1 <= 0.05",
        "seeds": SEEDS, "n": n, "chance_top1": 1.0 / n,
        "gram_dictionary_attack_rotation_only": summarize(gram_rot),
        "known_plaintext_k10": summarize(known10),
        "known_plaintext_k50": summarize(known50),
        "adaptive_chosen_plaintext_budget50": summarize(adapt),
        "random_known_pair_selection_budget50": summarize(rand_sel),
        "cross_session_gram_linking_fresh_rotation": summarize(cross),
        "key_reuse_direct_linking": summarize(key_reuse),
        "fresh_rotation_direct_linking": summarize(fresh_direct),
        "noise_sweep": {str(s): {"gram_attack_top1":
                                 summarize(noise_top1[s]),
                                 "utility_cosine":
                                 summarize(noise_util[s])}
                        for s in noise_sigmas},
        "redaction": redaction,
        "metadata": metadata,
        "baselines": {"no_protection_top1": 1.0,
                      "random_rotation_is_the_protection":
                          summarize(gram_rot),
                      "shuffled_dictionary_negative_control":
                          shuffled_control},
        "differential_privacy": {
            "is_dp": False,
            "reason": "no epsilon/delta, no sensitivity bound, no privacy "
                      "accountant; rotation+noise here is obfuscation, "
                      "not differential privacy"},
    }
    return record(
        "v3-ucb-privacy-attacks-e1", "UCB-PRIVACY",
        "universal-cognitive-bus", raw, "E1",
        "PASS" if protection_ok else "FAIL",
        "E1 attack simulation on real embeddings (subset 500 of A): "
        "attacker knows the dictionary/Gram profiles (strong attacker); "
        "results bound privacy under that model only. Not differential "
        "privacy (no epsilon/delta/accountant). Independent "
        "reimplementation, original code not run.",
        model_hash=model_hash)


def main():
    t0 = time.time()
    A, B, words, model_hash = load_embeddings()
    assert A.shape == B.shape == (2000, 384) and len(words) == 2000
    builders = [
        lambda: exp_holo_alignment(A, B, model_hash),
        lambda: exp_holo_hrr(A, model_hash),
        exp_jepa,
        lambda: exp_jko(A, B, model_hash),
        exp_ntp_rfc,
        exp_ntp_protocol,
        exp_ntp_original_not_run,
        lambda: exp_ucb(A, model_hash),
    ]
    records = []
    for build in builders:
        t = time.time()
        records.append(build())
        print(records[-1]["experiment_id"], records[-1]["status"],
              round(time.time() - t, 1), "s", flush=True)
    payload = {
        "generated_by": COMMAND,
        "generated_at": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": round(time.time() - t0, 2),
        "dataset": {"path": str(EMB_PATH), "sha256": DATASET_HASH,
                    "shape": list(A.shape),
                    "note": "A/B two embedding spaces, same 2000 words; "
                            "MiniLM/BGE per prior round, exact checkpoints "
                            "unknown"},
        "ledger_append": "NOT appended by this runner; main flow appends",
        "records": records,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(sanitize(payload), indent=2,
                                   ensure_ascii=False))
    for r in records:
        print(r["experiment_id"], r["evidence_level"], r["status"])
    print("wrote", OUT_PATH, "in", payload["runtime_seconds"], "s")


if __name__ == "__main__":
    main()
