"""Phase 3-4 independent reimplementations (physics/systems): axiom-latentshark
(RMT radar), yang-mills-rg (RG flow vs low-pass), ads-cft (MERA/wavelet energy
vs PCA/DCT baselines), neuralese-pocket-lab (public RFC vectors + tamper
rejection via NIRL's own RFC reimplementation; original APK code NOT run).
"""
import numpy as np

from core.benchmark_engine.engine import mean_ci


# --- axiom-latentshark: RMT / Marchenko-Pastur radar --------------------------

def _lambda_max_ratio(X):
    """lambda_max of sample covariance / Marchenko-Pastur upper edge."""
    n, p = X.shape
    Xc = X - X.mean(axis=0)
    cov = Xc.T @ Xc / n
    lam = float(np.linalg.eigvalsh(cov)[-1])
    edge = (1.0 + np.sqrt(p / n)) ** 2  # unit-variance MP edge
    return lam / edge


def run_axiom(seeds=range(10), n=400, p=40, trials_per_seed=60):
    """Detector: alarm if lambda_max/MP-edge > 1.15 (threshold calibrated on
    isotropic H0). Falsifiable claim tested: 'no false alarms on benign
    traffic'. Benign-but-correlated (AR(1) rho=0.5) and heavy-tailed traffic
    are held-out benign classes; planted rank-1 signal = detection power."""
    thr = 1.15
    per_seed = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        rates = {}
        for kind in ("isotropic", "ar1_correlated", "heavy_tail", "planted_signal"):
            alarms = 0
            for _ in range(trials_per_seed):
                if kind == "isotropic":
                    X = rng.standard_normal((n, p))
                elif kind == "ar1_correlated":
                    e = rng.standard_normal((n, p))
                    X = np.empty_like(e)
                    X[:, 0] = e[:, 0]
                    for j in range(1, p):
                        X[:, j] = 0.5 * X[:, j - 1] + np.sqrt(0.75) * e[:, j]
                elif kind == "heavy_tail":
                    X = rng.standard_t(3, size=(n, p)) / np.sqrt(3.0)
                else:
                    v = rng.standard_normal(p)
                    v /= np.linalg.norm(v)
                    X = rng.standard_normal((n, p)) + 1.5 * np.outer(
                        rng.standard_normal(n), v)
                alarms += _lambda_max_ratio(X) > thr
            rates[kind] = alarms / trials_per_seed
        per_seed.append({"seed": int(seed), **rates})
    agg = {k: mean_ci([s[k] for s in per_seed]) for k in
           ("isotropic", "ar1_correlated", "heavy_tail", "planted_signal")}
    return {"n": n, "p": p, "threshold_lambda_ratio": thr,
            "trials_per_seed_per_class": trials_per_seed,
            "per_seed": per_seed, "aggregate_alarm_rate": agg,
            "baseline": "same detector on isotropic Gaussian H0 (calibration class)",
            "held_out_benign": ["AR(1) rho=0.5 correlated", "Student-t(3) heavy tail"],
            # claim 'no false alarm on benign' holds only if held-out benign ~ H0
            "no_false_alarm_claim_holds": bool(
                agg["ar1_correlated"]["mean"] < 0.1
                and agg["heavy_tail"]["mean"] < 0.1)}


# --- yang-mills-rg: block-spin RG flow vs explicit low-pass -------------------

def _block_rg(field, steps):
    """Block-spin averaging: 2x2 block mean, upsample back (one RG step)."""
    out = field.copy()
    for _ in range(steps):
        h, w = out.shape
        blocked = out.reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
        out = np.repeat(np.repeat(blocked, 2, axis=0), 2, axis=1)
    return out


def _gaussian_lowpass(field, sigma):
    fy = np.fft.fftfreq(field.shape[0])[:, None]
    fx = np.fft.fftfreq(field.shape[1])[None, :]
    kernel = np.exp(-2 * (np.pi ** 2) * sigma ** 2 * (fx ** 2 + fy ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(field) * kernel))


def _spectral_band_energy(field):
    power = np.abs(np.fft.fft2(field - field.mean())) ** 2
    fy = np.fft.fftfreq(field.shape[0])[:, None]
    fx = np.fft.fftfreq(field.shape[1])[None, :]
    r = np.sqrt(fx ** 2 + fy ** 2)
    total = power.sum()
    return {"low_k_frac": float(power[r < 0.125].sum() / total),
            "high_k_frac": float(power[r >= 0.25].sum() / total)}


def run_yang_mills_rg(seeds=range(10)):
    """Does block-spin 'RG flow' do anything beyond low-pass filtering?
    Baseline: Gaussian low-pass with sigma tuned per seed to match RG output
    energy; compare outputs (cosine) and spectral band energies, held-out
    fields per seed."""
    per_seed = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        field = rng.standard_normal((64, 64))
        # smooth-ish gauge-like field: white noise + low-k component
        field = field + 2.0 * _gaussian_lowpass(rng.standard_normal((64, 64)), 4.0)
        rg = _block_rg(field, steps=2)
        best = None
        for sigma in np.linspace(0.5, 4.0, 36):
            lp = _gaussian_lowpass(field, sigma)
            cos = float(rg.ravel() @ lp.ravel()
                        / (np.linalg.norm(rg) * np.linalg.norm(lp)))
            if best is None or cos > best[0]:
                best = (cos, float(sigma), lp)
        per_seed.append({
            "seed": int(seed), "cosine_rg_vs_best_lowpass": best[0],
            "best_sigma": best[1],
            "energy_retained_rg": float(np.sum(rg ** 2) / np.sum(field ** 2)),
            "spectrum_before": _spectral_band_energy(field),
            "spectrum_after_rg": _spectral_band_energy(rg),
            "spectrum_after_lowpass": _spectral_band_energy(best[2])})
    agg = {k: mean_ci([s[k] for s in per_seed])
           for k in ("cosine_rg_vs_best_lowpass", "energy_retained_rg")}
    # Structural test: block-spin averaging is a LINEAR operator, hence a
    # linear filter by construction (kernel = box filter + decimation grid).
    rng = np.random.default_rng(123)
    F, G = rng.standard_normal((64, 64)), rng.standard_normal((64, 64))
    lin_err = float(np.max(np.abs(_block_rg(2.0 * F - 3.0 * G, 2)
                                  - (2.0 * _block_rg(F, 2) - 3.0 * _block_rg(G, 2)))))
    high_before = float(np.mean([s["spectrum_before"]["high_k_frac"] for s in per_seed]))
    high_after = float(np.mean([s["spectrum_after_rg"]["high_k_frac"] for s in per_seed]))
    return {"per_seed": per_seed, "aggregate": agg,
            "linearity_max_error": lin_err,
            "high_k_energy_frac_before": high_before,
            "high_k_energy_frac_after_rg": high_after,
            "baseline": "Gaussian low-pass, sigma tuned to maximise cosine with RG output",
            "beyond_lowpass_claim_holds": bool(lin_err > 1e-9)}


# --- ads-cft: MERA/wavelet compression energy vs PCA & DCT --------------------

def _haar2d(x):
    """Orthonormal 2D Haar transform (full, recursive on LL quadrant)."""
    out = x.astype(float).copy()
    n = out.shape[0]
    size = n
    while size > 1:
        half = size // 2
        block = out[:size, :size].copy()
        rows = np.empty_like(block)
        rows[:, :half] = (block[:, 0::2] + block[:, 1::2]) / np.sqrt(2)
        rows[:, half:] = (block[:, 0::2] - block[:, 1::2]) / np.sqrt(2)
        cols = np.empty_like(block)
        cols[:half, :] = (rows[0::2, :] + rows[1::2, :]) / np.sqrt(2)
        cols[half:, :] = (rows[0::2, :] - rows[1::2, :]) / np.sqrt(2)
        out[:size, :size] = cols
        size = half
    return out


def _dct_matrix(n):
    k = np.arange(n)[:, None]
    m = np.arange(n)[None, :]
    D = np.cos(np.pi * (2 * m + 1) * k / (2 * n)) * np.sqrt(2.0 / n)
    D[0, :] /= np.sqrt(2)
    return D


def run_ads_cft(seeds=range(10), keep_frac=0.05):
    """Energy retained keeping top-k coefficients: Haar (MERA-like hierarchy)
    vs DCT vs PCA/SVD (Eckart-Young optimal) at equal coefficient budget,
    on held-out smooth random fields (critical-like correlations)."""
    per_seed = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        field = _gaussian_lowpass(rng.standard_normal((64, 64)), 2.0)
        field = field / np.linalg.norm(field)
        k = int(keep_frac * field.size)
        energies = {}
        for name, coeffs in (("haar_mera_like", _haar2d(field)),
                             ("dct", _dct_matrix(64) @ field @ _dct_matrix(64).T)):
            flat = np.sort(coeffs.ravel() ** 2)[::-1]
            energies[name] = float(flat[:k].sum())  # total energy = 1
        svals = np.linalg.svd(field, compute_uv=False)
        # SVD budget: rank r stores r*(64+64+1) numbers; match k coefficients
        r = max(1, k // 129)
        energies["pca_svd_equal_storage"] = float(np.sum(svals[:r] ** 2))
        energies["pca_rank"] = r
        per_seed.append({"seed": int(seed), **energies})
    agg = {k: mean_ci([s[k] for s in per_seed])
           for k in ("haar_mera_like", "dct", "pca_svd_equal_storage")}
    sweep = {}
    for frac in (0.01, 0.05, 0.20):
        vals = {"haar_mera_like": [], "dct": []}
        for seed in seeds:
            rng = np.random.default_rng(seed)
            field = _gaussian_lowpass(rng.standard_normal((64, 64)), 2.0)
            field = field / np.linalg.norm(field)
            kk = int(frac * field.size)
            for name, coeffs in (("haar_mera_like", _haar2d(field)),
                                 ("dct", _dct_matrix(64) @ field @ _dct_matrix(64).T)):
                vals[name].append(float(np.sort(coeffs.ravel() ** 2)[::-1][:kk].sum()))
        sweep[str(frac)] = {k: mean_ci(v) for k, v in vals.items()}
    return {"keep_frac_sweep_energy": sweep, "keep_frac": keep_frac, "coefficients_kept": int(keep_frac * 4096),
            "per_seed": per_seed, "aggregate_energy_retained": agg,
            "baseline": "DCT top-k and PCA/SVD at equal storage (optimal linear)",
            "beats_classical_baseline": bool(
                agg["haar_mera_like"]["mean"] > agg["dct"]["mean"]
                and agg["haar_mera_like"]["mean"] > agg["pca_svd_equal_storage"]["mean"])}


# --- neuralese-pocket-lab: public RFC vectors + tamper rejection --------------

def run_pocket_lab(seeds=range(5)):
    """Verify public RFC 7748/8439/5869 vectors and AEAD tamper rejection
    with NIRL's independent RFC reimplementation. The original APK/repo code
    is NOT executed (no sandbox run of original code); device/APK claims
    therefore stay NOT_RUN."""
    from benchmarks.neuralese_sdk.crypto_suite import (aead_decrypt,
                                                       aead_encrypt,
                                                       test_rfc5869,
                                                       test_rfc7748,
                                                       test_rfc8439)
    vectors = {"rfc7748_x25519": test_rfc7748(), "rfc8439_aead": test_rfc8439(),
               "rfc5869_hkdf": test_rfc5869()}
    flips = rejected = 0
    for seed in seeds:
        rng = np.random.default_rng(seed)
        key, nonce = bytes(rng.integers(0, 256, 32, dtype=np.uint8)), \
            bytes(rng.integers(0, 256, 12, dtype=np.uint8))
        msg = bytes(rng.integers(0, 256, 64, dtype=np.uint8))
        ct, tag = aead_encrypt(key, nonce, msg, aad=b"nirl-phase34")
        assert aead_decrypt(key, nonce, ct, tag, aad=b"nirl-phase34") == msg
        blob = bytearray(ct + tag)
        for i in range(len(blob)):  # flip one bit in every byte position
            tampered = bytearray(blob)
            tampered[i] ^= 1 << (i % 8)
            flips += 1
            try:
                aead_decrypt(key, nonce, bytes(tampered[:-16]),
                             bytes(tampered[-16:]), aad=b"nirl-phase34")
            except Exception:
                rejected += 1
    ok = (vectors["rfc7748_x25519"]["alice_pub_ok"]
          and vectors["rfc7748_x25519"]["dh_symmetry_ok"]
          and vectors["rfc8439_aead"]["tag_ok"]
          and vectors["rfc5869_hkdf"]["okm_ok"] and rejected == flips)
    return {"rfc_vectors": vectors, "bit_flips_tested": flips,
            "bit_flips_rejected": rejected,
            "baseline": "RFC published test vectors (independent oracle)",
            "original_code_executed": False,
            "pass": bool(ok)}
