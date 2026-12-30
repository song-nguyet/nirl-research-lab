"""Independent HRR (holographic reduced representation) test suite for HoloNeuralese.
Implemented from the published HRR definition (circular convolution binding),
not copied from the audited repo. Synthetic data: evidence level E1."""
import numpy as np

def bind(a, b):
    return np.fft.irfft(np.fft.rfft(a) * np.fft.rfft(b), n=len(a))

def involution(a):
    return np.concatenate([a[:1], a[:0:-1]])

def unbind(c, a):
    return bind(c, involution(a))

def unit(rng, d):
    v = rng.standard_normal(d)
    return v / np.linalg.norm(v)

def cosine(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))

def test_inversion(d=1024, seed=0):
    rng = np.random.default_rng(seed)
    a, b = unit(rng, d), unit(rng, d)
    rec = unbind(bind(a, b), a)
    return {"cosine_recovered_vs_b": cosine(rec, b)}

def test_binding_unbinding(d=1024, seed=0):
    rng = np.random.default_rng(seed)
    keys = [unit(rng, d) for _ in range(8)]
    vals = [unit(rng, d) for _ in range(8)]
    bundle = sum(bind(k, v) for k, v in zip(keys, vals))
    sims = [cosine(unbind(bundle, k), v) for k, v in zip(keys, vals)]
    return {"mean_cosine": float(np.mean(sims)), "min_cosine": float(np.min(sims))}

def capacity_sweep(d=1024, ks=(4,8,16,24,32,48,64,96), seed=0, trials=20):
    """Top-1 identification of bound values from a codebook as K grows."""
    rng = np.random.default_rng(seed)
    codebook = np.stack([unit(rng, d) for _ in range(256)])
    out = {}
    for k in ks:
        correct = total = 0
        for _ in range(trials):
            idx = rng.choice(256, size=k, replace=False)
            keys = [unit(rng, d) for _ in range(k)]
            bundle = sum(bind(keys[i], codebook[idx[i]]) for i in range(k))
            for i in range(k):
                rec = unbind(bundle, keys[i])
                sims = codebook @ (rec / (np.linalg.norm(rec)+1e-12))
                correct += int(np.argmax(sims) == idx[i]); total += 1
        out[str(k)] = correct/total
    return {"d": d, "top1_by_k": out}

def test_crosstalk(d=1024, seed=0):
    rng = np.random.default_rng(seed)
    a, b, c = unit(rng, d), unit(rng, d), unit(rng, d)
    bundle = bind(a, b) + bind(a, c)
    return {"cosine_vs_b": cosine(unbind(bundle, a), b),
            "cosine_vs_c": cosine(unbind(bundle, a), c)}

def test_surgical_redaction(d=1024, seed=0):
    rng = np.random.default_rng(seed)
    keys = [unit(rng, d) for _ in range(6)]
    vals = [unit(rng, d) for _ in range(6)]
    bundle = sum(bind(k, v) for k, v in zip(keys, vals))
    redacted = bundle - bind(keys[0], vals[0])
    return {"removed_branch_cosine": cosine(unbind(redacted, keys[0]), vals[0]),
            "kept_branch_cosine": cosine(unbind(redacted, keys[1]), vals[1])}

def test_stego_spread_spectrum(d=4096, nbits=64, alpha=0.05, seed=0):
    """Spread-spectrum hiding in a capsule: can a keyed receiver recover bits,
    and does a simple energy detector notice? (Firewall robustness probe.)"""
    rng = np.random.default_rng(seed)
    cover = unit(rng, d)
    chips = np.stack([unit(rng, d) for _ in range(nbits)])
    bits = rng.integers(0, 2, nbits)
    stego = cover + alpha * sum((1 if b else -1) * chips[i] for i, b in enumerate(bits))
    stego /= np.linalg.norm(stego)
    recovered = np.array([1 if stego @ chips[i] > 0 else 0 for i in range(nbits)])
    return {"bit_recovery_rate": float(np.mean(recovered == bits)),
            "cover_cosine": cosine(cover, stego)}

def run_all(seed=0):
    return {"inversion": test_inversion(seed=seed),
            "binding_unbinding": test_binding_unbinding(seed=seed),
            "capacity": capacity_sweep(seed=seed),
            "crosstalk": test_crosstalk(seed=seed),
            "redaction": test_surgical_redaction(seed=seed),
            "stego": test_stego_spread_spectrum(seed=seed)}
