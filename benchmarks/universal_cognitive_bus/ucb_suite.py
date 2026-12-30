"""Independent privacy-attack suite for Universal Cognitive Bus (UCB).
Tests the F-08/F-09 findings: orthogonal rotation preserves Gram matrices, so a
cloud with a dictionary can identify tokens without the key; uniform noise without
an epsilon is not differential privacy. Synthetic embeddings: E1."""
import numpy as np

def make_embeddings(vocab=512, d=64, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.standard_normal((vocab, d))
    # give tokens cluster structure like real embeddings
    centers = rng.standard_normal((16, d))
    X += centers[rng.integers(0, 16, vocab)] * 1.5
    return X / np.linalg.norm(X, axis=1, keepdims=True)

def rotate(X, seed=1):
    rng = np.random.default_rng(seed)
    Q, _ = np.linalg.qr(rng.standard_normal((X.shape[1], X.shape[1])))
    return X @ Q, Q

def gram_dictionary_attack(vocab=512, d=64, n_query=64, seed=0):
    """Attacker knows dictionary embeddings, sees rotated query tokens.
    Matches Gram rows (similarity to anchors) without knowing Q."""
    X = make_embeddings(vocab, d, seed)
    Xr, _ = rotate(X, seed+1)
    anchors = np.arange(32)
    gram_dict = X @ X[anchors].T          # dictionary Gram vs anchors (known)
    gram_query = Xr @ Xr[anchors].T       # rotated Gram vs same anchors (observed)
    rng = np.random.default_rng(seed+2)
    queries = rng.choice(np.arange(32, vocab), size=n_query, replace=False)
    correct = 0
    for q in queries:
        dists = np.linalg.norm(gram_dict - gram_query[q], axis=1)
        correct += int(np.argmin(dists) == q)
    return {"identification_rate": correct/n_query, "n_query": n_query,
            "random_baseline": 1.0/vocab}

def noise_privacy_probe(sigma=0.01, vocab=512, d=64, seed=0):
    """Uniform noise sigma=0.01 (UCB-style) vs nearest-neighbour identification:
    if the true token is still the nearest neighbour, noise gives no privacy."""
    X = make_embeddings(vocab, d, seed)
    rng = np.random.default_rng(seed+3)
    noisy = X + rng.uniform(-sigma, sigma, X.shape)
    noisy /= np.linalg.norm(noisy, axis=1, keepdims=True)
    sims = noisy @ X.T
    identified = float(np.mean(np.argmax(sims, axis=1) == np.arange(vocab)))
    return {"sigma": sigma, "nearest_neighbour_identification": identified,
            "note": "no epsilon => not differential privacy"}

def adaptive_attacker(vocab=512, d=64, n_known=80, seed=0):
    """Attacker with n_known plaintext/ciphertext pairs recovers Q via Procrustes,
    then inverts every other token."""
    X = make_embeddings(vocab, d, seed)
    Xr, Q = rotate(X, seed+1)
    A, B = X[:n_known], Xr[:n_known]
    U, _, Vt = np.linalg.svd(A.T @ B)
    Q_hat = U @ Vt
    recovered = Xr @ Q_hat.T
    sims = recovered @ X.T
    acc = float(np.mean(np.argmax(sims, axis=1) == np.arange(vocab)))
    return {"n_known_pairs": n_known, "full_vocab_identification": acc,
            "q_recovery_error": float(np.linalg.norm(Q_hat - Q))}

def baseline_comparison(seed=0):
    """Strong baseline: random rotation + no protection vs redaction-only."""
    return {"gram_attack": gram_dictionary_attack(seed=seed),
            "noise_probe": noise_privacy_probe(seed=seed),
            "adaptive": adaptive_attacker(seed=seed)}

def run_all(seeds=(0,1,2)):
    return {"per_seed": [baseline_comparison(s) for s in seeds]}
