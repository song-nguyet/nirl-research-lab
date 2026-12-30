# benchmarks/jko_neuralese — independent Phase-2 benchmark

Suite: `jko_suite.py`, `run_all()` → JSON-serializable dict. Fixed seeds
(0,1,2 where multi-seed). Runtime ≈ 6 min on this VM.

## Evidence level: E1 SYNTHETIC — no real embeddings in the audited repo

Audited copy: `jko-neuralese` commit `d87c57ea43494e88f122b6ef9ac323b89800c816`.
`artifacts/` contains only six metrics JSON files (no `.npy`/`.npz`/
`.safetensors` anywhere in the repo). The training scripts load embedding
caches from an external directory (`$TMPDIR/cross_family_safetensors_v2/*.npy`,
defaulting to an Android/AntiGem path) and the trained checkpoints exist only
as GitHub Release downloads. **The claimed numbers therefore cannot be
re-derived from the repo alone**; this suite tests the mechanism on synthetic
embeddings instead and the exact claims stay INCONCLUSIVE (below).

Claims under test (README/paper of audited repo):

1. **3-LLM bridge**: residual gated-SiLU + symmetric InfoNCE bridge
   Qwen2.5-0.5B (896-D) → GPT-2 (768-D) → SmolLM2-135M (576-D) over matched
   *token-embedding rows*, 3,615 train / 400 held-out shared BPE words:
   2-hop Top-1 **99.75%** / Top-10 100% (400-way bank), direct 100%,
   full 4,015-bank direct Top-1 98.25%; linear ridge warm-start ("Ridge-
   Procrustes", not orthogonal) 48.0% direct, 2.25% 2-hop; unaligned 0%.
   Note: the JKO/Wasserstein machinery is *not* part of this bridge — it is a
   supervised contrastive MLP. Split protocol in the script is clean
   (seed 20261215, held-out excluded from training).
2. **30-layer relay**: SSPJ-sanitized Qwen embedding rows → learned relay →
   SmolLM2 layers 0..29, 12 hand-authored analogy probes, single run:
   Top-1 8.33% → **33.33%** (1/12 → 4/12), Top-5 8.33% → 75% (9/12);
   gradient-check relative L2 error 11.23%.

## Synthetic setup

4,015 items, 3,615 anchors / 400 held-out (repo scale); dims 256/224/192
(scaled-down 896/768/576); latent dim 256 with 64 semantic clusters; each
family view = random projection + family-specific gated nonlinearity +
anisotropy (shared mean direction) + Gaussian noise, L2-normalised. Two
regimes: **mild** (noise 0.45, nonlin 0.7) and **hard** (noise 0.9,
nonlin 1.2; chosen so the ridge baseline lands near the repo's 48% linear
baseline — a difficulty calibration, not a fit to the headline number).
InfoNCE bridge re-implemented from the audited script's spec (hidden 128,
temp 0.07, AdamW, cosine attraction; 30 epochs vs repo's 55 for VM runtime).

## Results (measured 2026-12-30)

### (a) Bridge, held-out 400-way retrieval (Top-1 / Top-10 / mean gold cosine)

| method | mild | hard |
|---|---|---|
| identity (truncate) | 0.005 / 0.023 / 0.003 | 0.003 / 0.020 / 0.004 |
| random rotation | 0.000 / 0.018 / −0.004 | 0.000 / 0.028 / −0.000 |
| ridge direct | 0.928 / 1.000 / 0.744 | 0.513 / 1.000 / 0.536 |
| ridge direct, full 4,015 bank | 0.683 / 0.950 | 0.148 / 0.558 |
| ridge 2-hop | 0.550 / 1.000 / 0.655 | 0.245 / 0.868 / 0.465 |
| **InfoNCE direct** | **1.000 / 1.000 / 0.686** | **0.678 / 1.000 / 0.417** |
| InfoNCE direct, full bank | 0.998 / 1.000 | 0.240 / 0.690 |
| **InfoNCE 2-hop** | **0.985 / 1.000 / 0.553** | **0.390 / 0.985 / 0.354** |

Mechanism reproduces qualitatively: InfoNCE ≫ ridge ≫ identity/random, and
Top-1 can be near-perfect while gold cosine is only ~0.55–0.69 (same pattern
as repo: 99.75% at cosine 0.676). But the absolute level is regime-fragile:
in the hard regime (ridge ≈ repo's linear baseline) InfoNCE reaches only
67.8% direct / 39.0% 2-hop, far from 99.75%. Real token embeddings may be
much closer to the mild regime (shared BPE words, near-isomorphic geometry is
well documented) — synthetic data cannot decide which regime reality is in.
Each extra hop costs a lot unless per-hop retrieval is already near-perfect
(ridge 2-hop collapses in both regimes; repo's linear 2-hop was 2.25%).

### (b) Relay chain of learned ridge bridges (hard regime, 3 seeds, mean±std Top-1)

| hops | 1 | 5 | 10 | 20 | 30 |
|---|---|---|---|---|---|
| relay chain | 0.629±0.005 | 0.021±0.004 | 0.003±0.000 | 0.003±0.000 | 0.003±0.000 |
| direct bridge to same final space | 0.629±0.005 | 0.602±0.021 | 0.681±0.030 | 0.684±0.011 | 0.669±0.016 |

Naive bridge chaining collapses to chance (1/400) by ~10 hops: each ridge
hop regresses toward the mean and compounds distortion, while a direct
bridge to the final space stays ~0.67 at every depth. Long relays only work
if every hop is near-lossless (as the repo's 2-hop claim requires) or are
trained end-to-end. This is a bridge-chain analogue, **not** the repo's
30-transformer-layer relay, which it does not reproduce.

### (c) Anchor budget (hard regime, held-out 400, Top-1 mean over seeds)

| anchors | 25 | 50 | 100 | 200 | 400 | 800 | 1600 | 3615 |
|---|---|---|---|---|---|---|---|---|
| ridge (3 seeds) | 0.037 | 0.049 | 0.088 | 0.138 | 0.203 | 0.336 | 0.438 | 0.538 |
| InfoNCE (2 seeds) | — | — | 0.201 | — | 0.450 | — | — | 0.680 |

No cliff, but no free lunch either: the bridge is supervised per model pair
and needs thousands of anchors to approach its ceiling; at ≤100 anchors it is
weak in absolute terms. "Zero-shot cross-family transfer" is not what is
being measured, in the repo or here.

### (d) Leakage — Gram-profile dictionary attack (hard regime, InfoNCE bridge)

Attacker knows 256 anchor pairs, observes bridged held-out vectors, matches
cosine-profile-to-references against a source-space dictionary:
**identification Top-1 = 0.963** (chance 0.0025; pure-rotation ceiling 1.000;
held-out Gram correlation source↔bridged = 0.598). A retrieval bridge
preserves identity by design — its output is effectively a re-identifiable
fingerprint of the input token, not an anonymised "thought". Any privacy
story for cross-family latent transfer needs an explicit sanitizer (the
repo's SSPJ addresses stego bits, not identity leakage) and must be measured
against this attack.

## Verdicts

- **99.75% held-out 2-hop bridge: INCONCLUSIVE.** Protocol in code is clean
  and the mechanism is plausible (mild synthetic regime: 98.5% 2-hop,
  100% direct), but no embeddings/checkpoints in repo → not independently
  re-derivable; hard regime shows the number is not a generic property of
  the method. Scope even if true: static token-embedding identity retrieval
  after supervised training on 3,615 pairs — not hidden states, sentences,
  or reasoning transfer.
- **33.33% 30-layer relay: INCONCLUSIVE (weak evidence).** 4/12 vs baseline
  1/12; Wilson 95% CIs [0.138, 0.609] vs [0.015, 0.354] overlap heavily;
  single run, hand-authored probes, 11.23% gradient-check error, no data in
  repo to rerun. Not distinguishable from baseline at this n.
- Relay-chain collapse, anchor hunger, and identity leakage above are
  properties of the *method family* measured here (E1), and bound how the
  claims should be read.

## Limits

Synthetic E1 only; scaled-down dims; 30 vs 55 InfoNCE epochs; relay part
uses ridge hops (nonlinear 30-hop chain not run — per-hop InfoNCE would
slow, not prevent, the compounding unless near-perfect); no transformer,
SSPJ, or JKO-flow reproduction. To upgrade evidence: vendor the matched
embedding matrices (or a script that downloads the three public models and
rebuilds the 4,015-word bank deterministically) plus checkpoint hashes.
