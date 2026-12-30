"""Independent Phase-2 NIRL benchmark for jko-neuralese cross-family bridges.

Evidence level: E1 SYNTHETIC. The audited repo (commit d87c57e) contains no
embedding matrices and no checkpoints: artifacts/ holds only metrics JSON,
the training scripts load .npy caches from an external TMPDIR directory, and
the .safetensors weights live only in the GitHub Release. The exact claimed
numbers (99.75% Top-1 held-out 2-hop bridge; 33.33% Top-1 30-layer relay on
12 probes) therefore cannot be re-derived from the repo alone. This suite
instead tests the *mechanism* on synthetic embeddings with semantic cluster
structure, per-family nonlinear distortion, anisotropy and noise, at the
repo's own scale (4,015 items, 3,615 train anchors / 400 held-out, 400-way
and full-bank retrieval):

  (a) direct + 2-hop bridge: identity / random-rotation baselines vs ridge
      (the repo's "linear Procrustes" warm-start) vs residual gated-SiLU
      InfoNCE bridge (the repo's v3 method, re-implemented from its spec);
  (b) relay chains of 1/5/10/20/30 learned ridge bridges, multi-seed;
  (c) anchor-budget sweep (ridge, multi-seed; nonlinear at selected budgets);
  (d) leakage: Gram-profile dictionary attack on bridged held-out vectors.

Two difficulty regimes (mild / hard per-family distortion+noise) are run for
(a) so the result is not tuned to one operating point. Fixed seeds.
"""
import numpy as np

SEEDS = (0, 1, 2)
N_ITEMS, N_TRAIN = 4015, 3615          # mirrors repo split sizes
DIMS = {"src": 256, "mid": 224, "tgt": 192}   # scaled-down 896/768/576
LATENT_DIM, N_CLUSTERS = 256, 64


def _norm(x):
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-12)


def make_latents(rng, n=N_ITEMS):
    """Semantic latents: cluster centre + individual component."""
    centres = _norm(rng.standard_normal((N_CLUSTERS, LATENT_DIM)))
    assign = rng.integers(0, N_CLUSTERS, n)
    z = 0.85 * centres[assign] + 0.65 * _norm(rng.standard_normal((n, LATENT_DIM)))
    return _norm(z)


def family_view(z, d_out, rng, noise, nonlin):
    """One model family's embedding space: random projection, elementwise
    gated nonlinearity (family-specific), anisotropy (shared mean direction,
    as in real token embeddings), Gaussian noise, L2-normalised rows."""
    a = rng.standard_normal((z.shape[1], d_out)) / np.sqrt(z.shape[1])
    h = z @ a
    gate = 1.0 / (1.0 + np.exp(-nonlin * (z @ (rng.standard_normal((z.shape[1], d_out))
                                               / np.sqrt(z.shape[1])))))
    x = h * (1.0 - nonlin * 0.5 + nonlin * gate)
    x = x + 0.35 * _norm(rng.standard_normal(d_out))          # anisotropy
    x = x + noise * rng.standard_normal(x.shape) / np.sqrt(d_out)
    return _norm(x).astype(np.float32)


def retrieval(pred, bank, gold):
    """Top-1/Top-10 (fractions) and mean gold cosine, repo-style eval."""
    sims = _norm(pred) @ _norm(bank).T
    order = np.argsort(-sims, axis=1)
    top1 = float(np.mean(order[:, 0] == gold))
    top10 = float(np.mean([gold[i] in order[i, :10] for i in range(len(gold))]))
    cos = float(np.mean(sims[np.arange(len(gold)), gold]))
    return {"top1": top1, "top10": top10, "mean_gold_cosine": cos}


def ridge_bridge(x_tr, y_tr, reg=18.0):
    """Repo warm-start: ridge regression src->tgt (they call it
    'Ridge-Procrustes'; it is not orthogonal)."""
    gram = x_tr.T @ x_tr + reg * np.eye(x_tr.shape[1])
    return np.linalg.solve(gram, x_tr.T @ y_tr)


class InfoNCEBridge:
    """Residual gated-SiLU bridge, symmetric InfoNCE + cosine attraction,
    AdamW -- re-implemented from the audited script's published spec."""

    def __init__(self, w0, hidden=128, seed=0):
        rng = np.random.default_rng(seed)
        d_in, d_out = w0.shape
        s = 0.08 / np.sqrt(d_in)
        self.P = {"W0": w0.astype(np.float32).copy(),
                   "U1": (rng.standard_normal((d_in, hidden)) * s).astype(np.float32),
                   "U2": (rng.standard_normal((d_in, hidden)) * s).astype(np.float32),
                   "W2": np.zeros((hidden, d_out), dtype=np.float32)}
        self.m = {k: np.zeros_like(v) for k, v in self.P.items()}
        self.v = {k: np.zeros_like(v) for k, v in self.P.items()}
        self.t = 0

    def forward(self, x):
        a1, a2 = x @ self.P["U1"], x @ self.P["U2"]
        sig = 1.0 / (1.0 + np.exp(-np.clip(a1, -18, 18)))
        h = (a1 * sig) * a2
        y_raw = x @ self.P["W0"] + h @ self.P["W2"]
        norm = np.linalg.norm(y_raw, axis=1, keepdims=True) + 1e-9
        return y_raw / norm, (x, a1, sig, a2, h, y_raw / norm, norm)

    def train(self, x, y, epochs=30, batch=256, temp=0.07, seed=0):
        batch = min(batch, len(x))
        rng = np.random.default_rng(seed)
        n = len(x)
        for ep in range(epochs):
            lr = 0.0028 * 0.5 * (1 + np.cos(np.pi * ep / epochs)) + 1e-4
            order = rng.permutation(n)
            for s0 in range(0, n - batch + 1, batch) or [0]:
                idx = order[s0:s0 + batch]
                xb, yb = x[idx], y[idx]
                pred, (xx, a1, sig, a2, h, yhat, norm) = self.forward(xb)
                logits = pred @ yb.T / temp
                def softmax_rows(lg):
                    e = np.exp(lg - lg.max(axis=1, keepdims=True))
                    return e / e.sum(axis=1, keepdims=True)
                pr, pc = softmax_rows(logits), softmax_rows(logits.T)
                dlogits = 0.5 * ((pr - np.eye(batch)) + (pc.T - np.eye(batch))) / (batch * temp)
                dpred = dlogits @ yb - 0.35 * yb / batch
                dy_raw = (dpred - yhat * np.sum(dpred * yhat, axis=1, keepdims=True)) / norm
                dh = dy_raw @ self.P["W2"].T
                dsilu = sig * (1 + a1 * (1 - sig))
                grads = {"W0": xx.T @ dy_raw, "W2": h.T @ dy_raw,
                         "U1": xx.T @ (dh * a2 * dsilu), "U2": xx.T @ (dh * (a1 * sig))}
                self.t += 1
                for k, p in self.P.items():
                    g = grads[k]
                    self.m[k] = 0.9 * self.m[k] + 0.1 * g
                    self.v[k] = 0.999 * self.v[k] + 0.001 * g * g
                    mh = self.m[k] / (1 - 0.9 ** self.t)
                    vh = self.v[k] / (1 - 0.999 ** self.t)
                    p -= (lr * (0.25 if k == "W0" else 1.0)) * (mh / (np.sqrt(vh) + 1e-8) + 2e-4 * p)
        return self

    def predict(self, x):
        return self.forward(x)[0]


def _split(rng):
    perm = rng.permutation(N_ITEMS)
    return perm[:N_TRAIN], perm[N_TRAIN:]


def part_a_bridge(seed, noise, nonlin):
    rng = np.random.default_rng(seed)
    z = make_latents(rng)
    xs = family_view(z, DIMS["src"], rng, noise, nonlin)
    xm = family_view(z, DIMS["mid"], rng, noise, nonlin)
    xt = family_view(z, DIMS["tgt"], rng, noise, nonlin)
    tr, te = _split(rng)
    gold400, gold_full = np.arange(len(te)), te
    out = {}
    # Baselines: identity (truncate src to tgt dim), random rotation.
    out["identity_truncate"] = retrieval(xs[te][:, :DIMS["tgt"]], xt[te], gold400)
    q, _ = np.linalg.qr(rng.standard_normal((DIMS["src"], DIMS["src"])))
    out["random_rotation"] = retrieval((xs[te] @ q)[:, :DIMS["tgt"]], xt[te], gold400)
    # Ridge direct + 2-hop.
    w_st = ridge_bridge(xs[tr], xt[tr])
    out["ridge_direct"] = retrieval(xs[te] @ w_st, xt[te], gold400)
    out["ridge_direct_full_bank"] = retrieval(xs[te] @ w_st, xt, gold_full)
    w_sm, w_mt = ridge_bridge(xs[tr], xm[tr]), ridge_bridge(xm[tr], xt[tr])
    out["ridge_2hop"] = retrieval(_norm(xs[te] @ w_sm) @ w_mt, xt[te], gold400)
    # Nonlinear InfoNCE direct + 2-hop (repo v3 method).
    br_st = InfoNCEBridge(w_st, seed=seed + 101).train(xs[tr], xt[tr], seed=seed)
    out["infonce_direct"] = retrieval(br_st.predict(xs[te]), xt[te], gold400)
    out["infonce_direct_full_bank"] = retrieval(br_st.predict(xs[te]), xt, gold_full)
    br_sm = InfoNCEBridge(w_sm, seed=seed + 202).train(xs[tr], xm[tr], seed=seed)
    br_mt = InfoNCEBridge(w_mt, seed=seed + 303).train(xm[tr], xt[tr], seed=seed)
    out["infonce_2hop"] = retrieval(br_mt.predict(br_sm.predict(xs[te])), xt[te], gold400)
    out["_views"] = (xs, xt, tr, te, br_st)   # reused by leakage part
    return out


def part_b_relay(seeds=SEEDS, hops=(1, 5, 10, 20, 30), noise=0.9, nonlin=1.2):
    """Chain of learned ridge bridges through fresh family spaces each hop.
    Also direct bridge first->last space, for comparison at each depth."""
    per_seed = []
    for seed in seeds:
        rng = np.random.default_rng(1000 + seed)
        z = make_latents(rng)
        tr, te = _split(rng)
        views = [family_view(z, 256 if i % 2 == 0 else 224, rng, noise, nonlin)
                 for i in range(max(hops) + 1)]
        row = {}
        cur_te, _cur_tr = views[0][te], views[0][tr]
        done = 0
        for h in hops:
            while done < h:
                w = ridge_bridge(views[done][tr], views[done + 1][tr])
                cur_te = _norm(cur_te @ w)
                done += 1
            row[f"relay_{h}hop"] = retrieval(cur_te, views[h][te], np.arange(len(te)))["top1"]
            w_direct = ridge_bridge(views[0][tr], views[h][tr])
            row[f"direct_to_hop{h}"] = retrieval(views[0][te] @ w_direct,
                                                 views[h][te], np.arange(len(te)))["top1"]
        per_seed.append(row)
    agg = {}
    for k in per_seed[0]:
        vals = [r[k] for r in per_seed]
        agg[k] = {"mean_top1": float(np.mean(vals)), "std_top1": float(np.std(vals)),
                  "per_seed": [float(v) for v in vals]}
    return agg


def part_c_anchor_sweep(seeds=SEEDS, budgets=(25, 50, 100, 200, 400, 800, 1600, 3615),
                        noise=0.9, nonlin=1.2):
    ridge_vals = {b: [] for b in budgets}
    nonlin_vals = {b: [] for b in (100, 400, 3615)}
    for seed in seeds:
        rng = np.random.default_rng(2000 + seed)
        z = make_latents(rng)
        xs = family_view(z, DIMS["src"], rng, noise, nonlin)
        xt = family_view(z, DIMS["tgt"], rng, noise, nonlin)
        tr, te = _split(rng)
        for b in budgets:
            w = ridge_bridge(xs[tr[:b]], xt[tr[:b]])
            ridge_vals[b].append(retrieval(xs[te] @ w, xt[te], np.arange(len(te)))["top1"])
            if b in nonlin_vals and seed in SEEDS[:2]:
                br = InfoNCEBridge(w, seed=seed + 7).train(xs[tr[:b]], xt[tr[:b]], seed=seed)
                nonlin_vals[b].append(retrieval(br.predict(xs[te]), xt[te],
                                                np.arange(len(te)))["top1"])
    return {
        "ridge": {str(b): {"mean_top1": float(np.mean(v)), "std_top1": float(np.std(v))}
                  for b, v in ridge_vals.items()},
        "infonce": {str(b): {"mean_top1": float(np.mean(v)), "std_top1": float(np.std(v))}
                    for b, v in nonlin_vals.items()},
        "held_out_size": int(N_ITEMS - N_TRAIN), "candidate_bank": int(N_ITEMS - N_TRAIN),
    }


def part_d_leakage(views, n_refs=256, seed=0):
    """Dictionary attack: attacker knows anchor pairs (reference profiles in
    both spaces) and observes bridged held-out vectors. Identify each by
    matching its cosine profile to target-space references against source
    dictionary profiles to source-space references."""
    xs, xt, tr, te, bridge = views
    rng = np.random.default_rng(seed)
    refs = rng.choice(tr, size=n_refs, replace=False)
    bridged = _norm(bridge.predict(xs[te]))
    prof_obs = bridged @ _norm(xt[refs]).T            # observed, target space
    prof_dict = _norm(xs[te]) @ _norm(xs[refs]).T     # dictionary, source space
    sims = _norm(prof_obs) @ _norm(prof_dict).T
    ident = float(np.mean(np.argmax(sims, axis=1) == np.arange(len(te))))
    # Gram preservation on held-out pairs.
    g_src = _norm(xs[te]) @ _norm(xs[te]).T
    g_brg = bridged @ bridged.T
    iu = np.triu_indices(len(te), k=1)
    gram_corr = float(np.corrcoef(g_src[iu], g_brg[iu])[0, 1])
    # Control: same attack with profiles from a random rotation (no bridge).
    q, _ = np.linalg.qr(rng.standard_normal((xs.shape[1], xs.shape[1])))
    prof_rand = _norm(xs[te] @ q) @ _norm(xs[refs] @ q).T
    # (rotation preserves Gram exactly -- included to show the ceiling)
    sims_r = _norm(prof_rand) @ _norm(prof_dict).T
    ident_rot = float(np.mean(np.argmax(sims_r, axis=1) == np.arange(len(te))))
    return {"identification_top1": ident, "chance": 1.0 / len(te),
            "gram_correlation": gram_corr, "n_refs": n_refs,
            "identification_top1_pure_rotation_ceiling": ident_rot}


def run_all():
    regimes = {"mild": {"noise": 0.45, "nonlin": 0.7},
               "hard": {"noise": 0.9, "nonlin": 1.2}}
    part_a, views_for_leak = {}, None
    for name, cfg in regimes.items():
        res = part_a_bridge(seed=0, **cfg)
        if name == "hard":
            views_for_leak = res.pop("_views")
        else:
            res.pop("_views")
        part_a[name] = res
    return {
        "suite": "jko_neuralese",
        "evidence_level": "E1_synthetic",
        "real_embeddings_in_repo": False,
        "note": ("No embedding/checkpoint artifacts in audited repo; synthetic "
                 "cluster-structured embeddings, per-family nonlinear distortion "
                 "+ anisotropy + noise. Mechanism test only, not a re-derivation "
                 "of the claimed 99.75% / 33.33%."),
        "config": {"n_items": N_ITEMS, "n_train_anchors": N_TRAIN,
                   "n_held_out": N_ITEMS - N_TRAIN, "dims": DIMS,
                   "latent_dim": LATENT_DIM, "n_clusters": N_CLUSTERS,
                   "regimes": regimes, "seeds": list(SEEDS)},
        "a_bridge": part_a,
        "b_relay_chain_ridge": part_b_relay(),
        "c_anchor_sweep": part_c_anchor_sweep(),
        "d_leakage_hard_regime": part_d_leakage(views_for_leak),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(run_all(), indent=2))
