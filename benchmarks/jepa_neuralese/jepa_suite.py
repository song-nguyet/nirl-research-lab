"""Independent Phase-2 benchmark suite for jepa-neuralese (NIRL).

Reimplemented from the claim statements in CLAIMS.md / NEGATIVE_RESULTS.md
of the audited repo (commit 48c427101d109414efa7862269477456a4150c63),
NOT copied from its Rust code. Pure numpy, hand-written gradients, Adam.
No cargo / PyTorch available in this environment, so the original Rust
telemetry is not re-run; this is an independent reimplementation on
synthetic data (evidence level E1).

Components
----------
(a) sj1_algebra        : two-sided whitening => singular values of the
                         optimal linear predictor == canonical correlations.
(b) encoder_learning   : MLP encoder trained VICReg-style (invariance +
                         variance hinge + covariance decorrelation, weights
                         25/25/1 as in VICReg) on 4x4 sprites with known
                         content (one-hot class + position); held-out CCA
                         rho_sum_top4 vs raw-pixel oracle CCA. Multi-seed.
(c) representation     : held-out linear probe (ridge, closed form) from
                         learned representation vs raw pixels vs random
                         projection / untrained encoder.
(d) pendulum_predictors: MLP predictor vs linear ridge vs EDMD (lifted
                         dictionary of the audited repo) on the pendulum
                         omega' = a - 0.5*sin(theta), dt=0.1; held-out
                         multi-step rollout RMSE. Also the SJ-3/T4 metric:
                         leading canonical correlation of ([sin,cos]_t,
                         [sin,cos]_{t+1}) vs the repo's analytic 0.995,
                         and EDMD leading eigenvalue magnitude.
(e) collapse_check     : effective rank / spectral entropy / per-dim std
                         with vs without variance+covariance regularization
                         (same seeds, init and data as (b)).

All seeds are fixed and recorded in the returned dict. run_all() returns
a JSON-serializable dict.
"""
import numpy as np

SEEDS = list(range(8))          # encoder / collapse / probe seeds
PENDULUM_SEEDS = list(range(8))
SJ1_SEEDS = list(range(10))


# ---------------------------------------------------------------- helpers
def _f(x):
    return float(x)


def _mean_std(vals):
    v = np.asarray(vals, dtype=float)
    return {"mean": _f(v.mean()), "std": _f(v.std(ddof=1)) if len(v) > 1 else 0.0,
            "per_seed": [_f(x) for x in v]}


def _center(X):
    return X - X.mean(axis=0, keepdims=True)


def _whitening_matrix(X, eps=1e-10):
    """Symmetric inverse sqrt of covariance of X (columns = variables)."""
    Xc = _center(X)
    cov = Xc.T @ Xc / len(X)
    evals, evecs = np.linalg.eigh(cov)
    evals = np.maximum(evals, eps)
    return evecs @ np.diag(evals ** -0.5) @ evecs.T


def canonical_correlations(X, Y, ridge=1e-8):
    """CCA via two-sided whitening + SVD of cross-covariance."""
    Xc, Yc = _center(X), _center(Y)
    n = len(X)
    cxx = Xc.T @ Xc / n + ridge * np.eye(X.shape[1])
    cyy = Yc.T @ Yc / n + ridge * np.eye(Y.shape[1])
    cxy = Xc.T @ Yc / n

    def inv_sqrt(C):
        w, V = np.linalg.eigh(C)
        return V @ np.diag(np.maximum(w, 1e-12) ** -0.5) @ V.T

    M = inv_sqrt(cxx) @ cxy @ inv_sqrt(cyy)
    s = np.linalg.svd(M, compute_uv=False)
    return np.clip(np.sort(s)[::-1], 0.0, 1.0)


def effective_rank(Z):
    """exp(spectral entropy) of covariance eigenvalues; also entropy, std."""
    Zc = _center(Z)
    cov = Zc.T @ Zc / len(Z)
    evals = np.maximum(np.linalg.eigvalsh(cov), 0.0)
    total = evals.sum()
    if total <= 0:
        return 0.0, 0.0, 0.0
    p = evals / total
    p = p[p > 0]
    entropy = -float(np.sum(p * np.log(p)))
    return float(np.exp(entropy)), entropy, float(np.sqrt(np.diag(cov)).mean())


# ---------------------------------------------------------------- (a) SJ-1
def sj1_algebra(seeds=SJ1_SEEDS, n=4000):
    """Whitened predictor singular values vs canonical correlations.

    Data: shared latent factors + private noise, mixed by random matrices,
    so canonical correlations are interior (not 0/1). Predictor = OLS from
    whitened X to whitened Y. Control: OLS predictor WITHOUT whitening
    (singular values should NOT match rho in general).
    """
    diffs, diffs_ctrl, rhos = [], [], []
    for seed in seeds:
        rng = np.random.default_rng(1000 + seed)
        dx, dy, dz = 6, 5, 4
        Z = rng.standard_normal((n, dz)) * np.array([1.0, 0.8, 0.6, 0.4])
        X = Z @ rng.standard_normal((dz, dx)) + 0.7 * rng.standard_normal((n, dx))
        Y = Z @ rng.standard_normal((dz, dy)) + 0.7 * rng.standard_normal((n, dy))
        rho = canonical_correlations(X, Y, ridge=0.0)
        rhos.append(rho)
        # two-sided whitening, then OLS predictor in whitened coordinates
        Xw = _center(X) @ _whitening_matrix(X)
        Yw = _center(Y) @ _whitening_matrix(Y)
        W, *_ = np.linalg.lstsq(Xw, Yw, rcond=None)
        sv = np.sort(np.linalg.svd(W, compute_uv=False))[::-1]
        k = min(len(sv), len(rho))
        diffs.append(np.max(np.abs(sv[:k] - rho[:k])))
        # control: no whitening
        Wc, *_ = np.linalg.lstsq(_center(X), _center(Y), rcond=None)
        svc = np.sort(np.linalg.svd(Wc, compute_uv=False))[::-1]
        diffs_ctrl.append(np.max(np.abs(svc[:k] - rho[:k])))
    return {
        "seeds": list(seeds), "n": n, "dims": {"x": 6, "y": 5, "latent": 4},
        "rho_mean": [_f(x) for x in np.mean(rhos, axis=0)],
        "max_abs_diff_whitened": _mean_std(diffs),
        "max_abs_diff_unwhitened_control": _mean_std(diffs_ctrl),
        "note": "Identity is algebraic: with exact whitening the OLS "
                "predictor equals the whitened cross-covariance whose "
                "singular values define CCA. Confirms the proposition, "
                "not an empirical property of learned encoders.",
    }


# ---------------------------------------------------------------- sprites
def gen_sprites(rng, n):
    """4x4 sprites, 4 classes, offsets in {0,1}^2 (same family as audited
    repo's gen_content_batch, reimplemented). Content = one-hot class (4)
    + offset/3 (2). Only 16 distinct clean images exist."""
    images = np.zeros((n, 16))
    content = np.zeros((n, 6))
    labels = np.zeros(n, dtype=int)
    shapes = {
        0: [(1, 0), (1, 1), (1, 2), (0, 1), (2, 1)],          # plus
        1: [(0, 0), (1, 0), (0, 1), (1, 1)],                  # square
        2: [(0, 0), (1, 1), (2, 2)],                          # diagonal
        3: [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)],          # L
    }
    for i in range(n):
        cls = int(rng.integers(4)); ox = int(rng.integers(2)); oy = int(rng.integers(2))
        for (x, y) in shapes[cls]:
            if x + ox < 4 and y + oy < 4:
                images[i, (y + oy) * 4 + (x + ox)] = 1.0
        content[i, cls] = 1.0
        content[i, 4] = ox / 3.0
        content[i, 5] = oy / 3.0
        labels[i] = cls
    return images, content, labels


def nuisance_view(rng, images, strength=0.15):
    b = 0.8 + 0.4 * rng.random((len(images), 1))
    return images * b + strength * rng.standard_normal(images.shape)


# ---------------------------------------------------------------- MLP+Adam
class MLP:
    def __init__(self, rng, d_in, d_hid, d_out):
        self.W1 = rng.standard_normal((d_in, d_hid)) * np.sqrt(2.0 / d_in)
        self.b1 = np.zeros(d_hid)
        self.W2 = rng.standard_normal((d_hid, d_out)) * np.sqrt(1.0 / d_hid)
        self.b2 = np.zeros(d_out)

    def params(self):
        return [self.W1, self.b1, self.W2, self.b2]

    def forward(self, X):
        H = np.tanh(X @ self.W1 + self.b1)
        return H @ self.W2 + self.b2, (X, H)

    def backward(self, dZ, cache):
        X, H = cache
        dW2 = H.T @ dZ; db2 = dZ.sum(axis=0)
        dH = (dZ @ self.W2.T) * (1.0 - H ** 2)
        dW1 = X.T @ dH; db1 = dH.sum(axis=0)
        return [dW1, db1, dW2, db2]


class Adam:
    def __init__(self, params, lr=3e-3, wd=1e-4):
        self.m = [np.zeros_like(p) for p in params]
        self.v = [np.zeros_like(p) for p in params]
        self.lr, self.wd, self.t = lr, wd, 0

    def step(self, params, grads):
        self.t += 1
        for i, (p, g) in enumerate(zip(params, grads)):
            g = g + self.wd * p
            self.m[i] = 0.9 * self.m[i] + 0.1 * g
            self.v[i] = 0.999 * self.v[i] + 0.001 * g ** 2
            mh = self.m[i] / (1 - 0.9 ** self.t)
            vh = self.v[i] / (1 - 0.999 ** self.t)
            p -= self.lr * mh / (np.sqrt(vh) + 1e-8)


def _vicreg_grad(Z, w_var, w_cov):
    """Gradient of variance-hinge + covariance terms for one view."""
    n, d = Z.shape
    Zc = _center(Z)
    dZ = np.zeros_like(Z)
    if w_var > 0:
        var = (Zc ** 2).mean(axis=0)
        std = np.sqrt(var + 1e-4)
        active = (std < 1.0).astype(float)
        # L = w_var * mean_j relu(1-std_j)
        dZ += w_var * (-active / (d * std)) * Zc / n
    if w_cov > 0:
        C = Zc.T @ Zc / (n - 1)
        off = C - np.diag(np.diag(C))
        # L = w_cov * sum_offdiag(C^2)/d
        dZc = w_cov * (4.0 / (d * (n - 1))) * (Zc @ off)
        dZ += dZc - dZc.mean(axis=0, keepdims=True)
    return dZ


def train_encoder(seed, w_var=25.0, w_cov=1.0, epochs=300, n_train=2048,
                  d_emb=16, d_hid=64, lr=3e-3):
    """VICReg-style training (invariance weight 25). Returns (encoder, data)."""
    rng = np.random.default_rng(2000 + seed)
    images, content, labels = gen_sprites(rng, n_train)
    view2 = nuisance_view(rng, images)
    enc = MLP(np.random.default_rng(3000 + seed), 16, d_hid, d_emb)
    opt = Adam(enc.params(), lr=lr)
    n, d = images.shape[0], d_emb
    for _ in range(epochs):
        Z1, c1 = enc.forward(images)
        Z2, c2 = enc.forward(view2)
        dZ1 = 25.0 * 2.0 * (Z1 - Z2) / (n * d) + _vicreg_grad(Z1, w_var, w_cov)
        dZ2 = 25.0 * 2.0 * (Z2 - Z1) / (n * d) + _vicreg_grad(Z2, w_var, w_cov)
        g1 = enc.backward(dZ1, c1)
        g2 = enc.backward(dZ2, c2)
        opt.step(enc.params(), [a + b for a, b in zip(g1, g2)])
    return enc, (images, content, labels)


def _ridge_probe_acc(F_train, y_train, F_test, y_test, classes=4, lam=1.0):
    Y = np.eye(classes)[y_train]
    A = np.hstack([F_train, np.ones((len(F_train), 1))])
    W = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ Y)
    B = np.hstack([F_test, np.ones((len(F_test), 1))])
    return float(np.mean(np.argmax(B @ W, axis=1) == y_test))


def encoder_learning_and_probe(seeds=SEEDS):
    """(b) held-out CCA vs oracle + (c) probe + (e) collapse ablation.

    One training run per seed serves (b)/(c); (e) retrains the same seed
    with w_var=w_cov=0 (invariance only)."""
    learned, oracle, gap = [], [], []
    learned_noisy, oracle_noisy, untrained_rho, randproj_rho = [], [], [], []
    probe_learned, probe_raw, probe_randproj, probe_untrained = [], [], [], []
    er_reg, ent_reg, std_reg = [], [], []
    er_noreg, ent_noreg, std_noreg = [], [], []
    n_eval = 2048
    for seed in seeds:
        enc, (images, content, labels) = train_encoder(seed)
        rng_eval = np.random.default_rng(4000 + seed)
        ev_images, ev_content, ev_labels = gen_sprites(rng_eval, n_eval)
        Z_eval, _ = enc.forward(ev_images)
        rho_l = canonical_correlations(Z_eval, ev_content, ridge=1e-6)
        rho_o = canonical_correlations(ev_images, ev_content, ridge=1e-6)
        learned.append(rho_l[:4].sum()); oracle.append(rho_o[:4].sum())
        gap.append(abs(rho_o[:4].sum() - rho_l[:4].sum()))
        # Discriminative variant: score embeddings of a *noisy* held-out
        # view (same nuisance family) instead of clean sprites, plus
        # untrained / random-projection controls on clean sprites. With
        # only 16 clean patterns and d_emb=16, clean CCA saturates at 4
        # for almost any injective embedding, trained or not.
        ev_noisy = nuisance_view(np.random.default_rng(4500 + seed), ev_images)
        Z_noisy, _ = enc.forward(ev_noisy)
        learned_noisy.append(canonical_correlations(
            Z_noisy, ev_content, ridge=1e-6)[:4].sum())
        oracle_noisy.append(canonical_correlations(
            ev_noisy, ev_content, ridge=1e-6)[:4].sum())
        # (c) probe: fit on train split embeddings, score held-out
        Z_train, _ = enc.forward(images)
        probe_learned.append(_ridge_probe_acc(Z_train, labels, Z_eval, ev_labels))
        probe_raw.append(_ridge_probe_acc(images, labels, ev_images, ev_labels))
        rng_rp = np.random.default_rng(5000 + seed)
        R = rng_rp.standard_normal((16, 16)) / 4.0
        probe_randproj.append(_ridge_probe_acc(images @ R, labels, ev_images @ R, ev_labels))
        untrained = MLP(np.random.default_rng(3000 + seed), 16, 64, 16)
        U_train, _ = untrained.forward(images); U_eval, _ = untrained.forward(ev_images)
        probe_untrained.append(_ridge_probe_acc(U_train, labels, U_eval, ev_labels))
        untrained_rho.append(canonical_correlations(
            U_eval, ev_content, ridge=1e-6)[:4].sum())
        randproj_rho.append(canonical_correlations(
            ev_images @ R, ev_content, ridge=1e-6)[:4].sum())
        # (e) collapse ablation
        er, ent, sd = effective_rank(Z_eval)
        er_reg.append(er); ent_reg.append(ent); std_reg.append(sd)
        enc0, _ = train_encoder(seed, w_var=0.0, w_cov=0.0)
        Z0, _ = enc0.forward(ev_images)
        er, ent, sd = effective_rank(Z0)
        er_noreg.append(er); ent_noreg.append(ent); std_noreg.append(sd)
    return {
        "seeds": list(seeds), "n_train": 2048, "n_eval_heldout": n_eval,
        "encoder": "MLP 16-64-16 tanh, VICReg weights inv/var/cov=25/25/1, "
                   "Adam lr=3e-3, 300 full-batch epochs, nuisance view "
                   "brightness U[0.8,1.2] + N(0,0.15)",
        "rho_sum_top4_learned": _mean_std(learned),
        "rho_sum_top4_oracle_raw_pixels": _mean_std(oracle),
        "rho_gap_abs": _mean_std(gap),
        "rho_sum_top4_learned_noisy_eval": _mean_std(learned_noisy),
        "rho_sum_top4_oracle_noisy_eval": _mean_std(oracle_noisy),
        "rho_gap_noisy_eval": _mean_std(
            [abs(o - l) for o, l in zip(oracle_noisy, learned_noisy)]),
        "rho_sum_top4_untrained_encoder_control": _mean_std(untrained_rho),
        "rho_sum_top4_random_projection_control": _mean_std(randproj_rho),
        "probe_acc_learned": _mean_std(probe_learned),
        "probe_acc_raw_pixels": _mean_std(probe_raw),
        "probe_acc_random_projection": _mean_std(probe_randproj),
        "probe_acc_untrained_encoder": _mean_std(probe_untrained),
        "probe_chance": 0.25,
        "collapse_with_var_cov_reg": {
            "effective_rank": _mean_std(er_reg),
            "spectral_entropy": _mean_std(ent_reg),
            "mean_per_dim_std": _mean_std(std_reg)},
        "collapse_invariance_only_no_reg": {
            "effective_rank": _mean_std(er_noreg),
            "spectral_entropy": _mean_std(ent_noreg),
            "mean_per_dim_std": _mean_std(std_noreg)},
        "note": "Only 16 distinct clean sprites exist (4 classes x 2x2 "
                "offsets); held-out batch reuses the same patterns, so "
                "probe/CCA measure pattern memorization + nuisance "
                "invariance, not generalization to new shapes.",
    }


# ---------------------------------------------------------------- pendulum
DT = 0.1


def pendulum_step(theta, omega, a):
    a = np.clip(a, -2.0, 2.0)
    omega = omega + (a - 0.5 * np.sin(theta)) * DT
    theta = theta + omega * DT
    theta = (theta + np.pi) % (2 * np.pi) - np.pi
    return theta, omega


def _obs(theta, omega):
    return np.stack([np.sin(theta), np.cos(theta), omega], axis=-1)


def gen_pendulum_transitions(rng, n_traj=240, length=50):
    S, A, S2 = [], [], []
    for _ in range(n_traj):
        theta = rng.uniform(-np.pi, np.pi); omega = rng.uniform(-2, 2)
        for _ in range(length):
            a = rng.uniform(-2, 2)
            nt, no = pendulum_step(theta, omega, a)
            S.append(_obs(theta, omega)); A.append(a); S2.append(_obs(nt, no))
            theta, omega = nt, no
    return np.array(S), np.array(A), np.array(S2)


def gen_pendulum_rollouts(rng, n_traj=200, horizon=25):
    trajs = []
    for _ in range(n_traj):
        theta = rng.uniform(-np.pi, np.pi); omega = rng.uniform(-2, 2)
        states, actions = [_obs(theta, omega)], []
        for _ in range(horizon):
            a = rng.uniform(-2, 2)
            theta, omega = pendulum_step(theta, omega, a)
            states.append(_obs(theta, omega)); actions.append(a)
        trajs.append((np.array(states), np.array(actions)))
    return trajs


def _phi(S):
    s, c, w = S[:, 0], S[:, 1], S[:, 2]
    return np.stack([s, c, w, s * c, s ** 2, c ** 2, w ** 2, s * w, c * w,
                     np.ones_like(s)], axis=1)


def _ridge_fit(X, Y, lam=1e-6):
    return np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ Y)


def train_mlp_predictor(seed, S, A, S2, steps=4000, batch=256, lr=3e-3):
    X = np.hstack([S, A[:, None]])
    Y = S2 - S
    rng = np.random.default_rng(6000 + seed)
    net = MLP(np.random.default_rng(6100 + seed), 4, 64, 3)
    opt = Adam(net.params(), lr=lr, wd=1e-5)
    for step in range(steps):
        idx = rng.integers(0, len(X), batch)
        pred, cache = net.forward(X[idx])
        dP = 2.0 * (pred - Y[idx]) / (batch * 3)
        opt.lr = lr * (0.3 if step > 0.7 * steps else 1.0)
        opt.step(net.params(), net.backward(dP, cache))
    return net


def pendulum_predictors(seeds=PENDULUM_SEEDS, horizons=(1, 5, 10, 25)):
    """(d) MLP vs linear vs EDMD rollout RMSE + SJ-3/T4 spectral metric."""
    errs = {m: {h: [] for h in horizons} for m in ("linear", "edmd", "mlp")}
    rho_lead, rho_rel_err, edmd_eig = [], [], []
    analytic = 1.0 - 0.5 * DT ** 2   # 0.995, the audited repo's reference
    for seed in seeds:
        rng = np.random.default_rng(7000 + seed)
        S, A, S2 = gen_pendulum_transitions(rng)
        # SJ-3/T4 metric on [sin,cos] only, as in the audited repo
        rho = canonical_correlations(S[:, :2], S2[:, :2], ridge=1e-6)
        rho_lead.append(rho[0])
        rho_rel_err.append(abs(rho[0] - analytic) / analytic)
        # models (fully observable state [sin,cos,omega] + action)
        Xlin = np.hstack([S, A[:, None], np.ones((len(S), 1))])
        Wlin = _ridge_fit(Xlin, S2)
        Xed = np.hstack([_phi(S), A[:, None]])
        Wed = _ridge_fit(Xed, _phi(S2))
        # EDMD operator on dictionary (autonomous part, a=0 slice)
        edmd_eig.append(np.max(np.abs(np.linalg.eigvals(Wed[:10, :10].T))))
        net = train_mlp_predictor(seed, S, A, S2)

        def step_linear(Sb, ab):
            return np.hstack([Sb, ab[:, None], np.ones((len(Sb), 1))]) @ Wlin

        def step_edmd(Sb, ab):
            return (np.hstack([_phi(Sb), ab[:, None]]) @ Wed)[:, :3]

        def step_mlp(Sb, ab):
            delta, _ = net.forward(np.hstack([Sb, ab[:, None]]))
            return Sb + delta

        steppers = {"linear": step_linear, "edmd": step_edmd, "mlp": step_mlp}
        trajs = gen_pendulum_rollouts(np.random.default_rng(8000 + seed))
        true_states = np.stack([t[0] for t in trajs])    # (B, H+1, 3)
        true_actions = np.stack([t[1] for t in trajs])   # (B, H)
        for name, step in steppers.items():
            s = true_states[:, 0].copy()
            for t in range(1, true_actions.shape[1] + 1):
                s = step(s, true_actions[:, t - 1])
                if t in horizons:
                    errs[name][t].append(float(np.sqrt(
                        np.mean((s - true_states[:, t]) ** 2))))
    out = {
        "seeds": list(seeds), "dt": DT,
        "dynamics": "omega += (a - 0.5*sin(theta))*dt; theta += omega*dt; "
                    "a ~ U[-2,2] iid; obs=[sin,cos,omega]",
        "train_transitions_per_seed": 12000,
        "heldout_rollouts_per_seed": 200,
        "rollout_rmse": {m: {str(h): _mean_std(errs[m][h]) for h in horizons}
                         for m in errs},
        "sj3_t4_metric": {
            "rho_leading_sincos": _mean_std(rho_lead),
            "analytic_reference_repo": analytic,
            "relative_error_vs_repo_reference": _mean_std(rho_rel_err),
            "edmd_leading_eigenvalue_magnitude": _mean_std(edmd_eig),
            "note": "Exact Jacobian of the semi-implicit Euler step at "
                    "theta=omega=0 is [[1-0.5*dt^2, dt],[-0.5*dt, 1]] with "
                    "det=1, so |eigenvalue|=1 exactly; the repo reference "
                    "0.995=1-0.5*dt^2 is the (1,1) entry, an approximation. "
                    "rho_leading near 0.995 therefore does not by itself "
                    "verify a Koopman eigenvalue.",
        },
    }
    return out


def run_all():
    return {
        "suite": "jepa_neuralese independent benchmark (NIRL Phase 2)",
        "evidence_level": "E1 synthetic, independent numpy reimplementation; "
                          "original Rust code not executed (no cargo/PyTorch "
                          "in environment)",
        "target_commit": "48c427101d109414efa7862269477456a4150c63",
        "sj1_algebra": sj1_algebra(),
        "encoder_probe_collapse": encoder_learning_and_probe(),
        "pendulum_predictors": pendulum_predictors(),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(run_all(), indent=2))
