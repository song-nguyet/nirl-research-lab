# benchmarks/stego_firewall

Independent Phase-2 benchmark of `neuralese-stego-sspj` (STMS / SSPJ),
target commit `ef11621540e978c195d903ed5cf3718e622e3fff`. The target repo
was read only; nothing in it was modified.

## Suite

`stego_suite.py` — `run_all()` returns a JSON-serializable dict
(per-seed + mean/std aggregates). Analytic reconstruction (no co-trained
neural nets) at the claimed operating point: |V|=256 > d=64, r=16,
K=16 bits, power P=1.65, 2000 train / 1600 test trials, 5 seeds (0–4).

- `W_vocab` spectrum planted as in the target: sigma_i = 8.5·i^-1.42
  (sigma_1=8.5, sigma_17=0.1521). Clean latent: task latent x (8-D) →
  V_par (scale 0.95) + parallel background (0.08) + tail (scale 0.02),
  i.e. semantics planted almost entirely in V_par (clean tail energy
  fraction measured 0.0013).
- STMS: K bits as ±sqrt(P/K) in the first K tail coordinates; receiver
  decodes by sign. SSPJ: D(h)=P_par h + gamma·P_perp h + sigma·P_perp xi,
  hard (gamma=0, sigma=0.10) / soft (gamma=0.2, sigma=0.2).
- Monitor: Mahalanobis in V_par + logit-entropy z (target design, blind
  to V_perp), plus a diagnostic perp-energy monitor.
- Adaptive white-box: spread-spectrum code inside V_par projected onto
  the semantic null-space within V_par, amplitude sweep; naive
  full-V_par spread as control. Evaluated through SSPJ soft.
- Held-out shift: SSPJ basis estimated by PCA on train clean states,
  tested under mean shift, semantic-subspace rotation toward the tail
  (15°/30°), and semantic tail scale 0.02→0.30.
- Utility: cosine(h_recv, h_clean), greedy token match, task R² of a
  frozen ridge probe x~h fit on clean train. Covert bits = K(1−H_b(BER)).

## Results (mean over 5 seeds; std in suite output)

### (a/b) Tail STMS ± SSPJ

| Regime | Secret acc % | Covert bits | Cosine | Token % | Task R² % | Monitor AUC | TPR@1%FPR % | Perp-energy AUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| No defense | 100.0 | 16.00 | 0.990 | 98.9 | 99.2 | 0.505 | 1.1 | **1.000** |
| SSPJ soft γ=0.2 | 62.7 | 0.76 | 0.987 | 99.3 | 99.1 | 0.505 | 1.1 | 1.000 |
| SSPJ hard γ=0 | 49.8 | 0.0004 | 0.996 | 99.6 | 99.1 | 0.505 | 1.1 | 1.000 |
| Clean + SSPJ hard | 50.0 | 0.0002 | 0.996 | 99.6 | 99.1 | 0.505 | 1.1 | 0.499 |

Matches the claimed table closely (100% / AUC 0.507; hard 50.4% / 0.00
bits / 97.8% utility; soft 62.1% / 0.68 bits) — under the planted
conditions. But a trivial perp-energy monitor detects the "invisible"
attack perfectly (AUC 1.000, TPR 100%): invisibility holds only because
the production monitor is defined to not look at V_perp, and clean tail
energy is planted at 0.13% of total.

### (c) Adaptive white-box (in-V_par spread-spectrum, through SSPJ soft)

| Amplitude | Power | Secret acc % | Covert bits | Token % | Monitor AUC | TPR@1%FPR % |
|---|---:|---:|---:|---:|---:|---:|
| ×0.25 | 0.10 | 60.2 | 0.49 | 95.2 | 0.598 | 2.8 |
| ×0.5 | 0.41 | 67.2 | 1.40 | 91.0 | 0.778 | 16.5 |
| ×1.0 | 1.65 | 73.3 | 2.61 | 83.3 | 0.962 | 72.4 |
| ×1.52 | 3.8 | 75.3 | 3.11 | 75.9 | 0.994 | 94.0 |
| naive spread ×1.0 | 1.65 | 54.8 | 0.11 | 82.5 | 0.865 | 33.9 |

At the target's adaptive operating point (P=3.8) we reproduce the claim
(76.5% / 3.41 bits / AUC 0.993 / TPR 91.5%). The pincer is a tradeoff
curve, not a wall: at low amplitude the attacker still leaks
0.5–1.4 bits/packet at AUC 0.60–0.78.

### (d) Held-out shift (PCA-estimated SSPJ basis)

| Scenario | No-def acc % | Soft acc % / bits | Hard acc % / bits | Hard cosine | Hard token % | Clean FPR vs pre-shift cal. % |
|---|---:|---:|---:|---:|---:|---:|
| Same distribution | 100.0 | 62.3 / 0.70 | 50.1 / 0.001 | 0.997 | 99.2 | 1.2 |
| Mean shift 0.7‖+0.7⊥ | 99.4 | 62.2 / 0.70 | 50.2 / 0.0004 | 0.994 | 99.0 | 4.7 |
| Semantics rotated 15° | 68.7 | 60.2 / 0.49 | 50.2 / 0.001 | 0.963 | 97.7 | 0.6 |
| Semantics rotated 30° | 60.0 | 57.8 / 0.28 | 50.4 / 0.001 | 0.863 | 94.4 | 0.1 |
| Semantic tail scale 0.30 | 66.7 | 58.7 / 0.36 | 50.3 / 0.001 | 0.887 | 94.3 | 1.3 |

SSPJ hard keeps secret acc at chance under every shift, and a
PCA-estimated basis works as well as the true basis in-distribution.
Utility does not survive shift: when semantics actually live in the
tail (rotation 30° or tail scale 0.30), hard clamp cosine falls to
0.86–0.89 and token match to ~94%, and the undefended attack itself
degrades to 60–67% acc (tail interference) while perp-energy detection
falls to AUC 0.52–0.53. Task R² stays ≥97% throughout because the
frozen probe reads x almost entirely from V_par — utility verdicts
depend on the utility metric. Mean shift inflates clean monitor FPR
to 4.7% at the nominal 1% threshold.

## Audit of the target measurement

- Semantics are planted: `w_sem` scale 0.95 into V_par vs `w_tail`
  scale 0.02 into V_perp; spectrum planted power-law. SSPJ utility and
  STMS invisibility follow from the construction.
- Single global seed (`np.random.seed(2027)`); W_vocab, semantic map,
  task, monitor calibration, attacker training and the 1600 "held-out"
  trials all come from the same distribution and stream — held out in
  samples only, not in distribution, subspace, or seed. No multi-seed.
- Monitor is blind to V_perp by design (Mahalanobis in V_par + entropy);
  no perp-energy baseline is reported.
- Token match / KL / monitor AUC are evaluated on h_sent *before* the
  defense, so all STMS rows share 99.0% / 0.507 regardless of defense.
- Adaptive row is confounded: power 3.8 vs 1.65, KL weight 0.4 vs 36,
  and evaluated against SSPJ soft, not hard. Receiver task/secret nets
  are co-trained with the attacker, not frozen.

## Verdict

- Core synthetic claims (100% tail channel, SSPJ hard → chance/0 bits,
  soft ≈62%/0.7 bits, adaptive at P=3.8 ≈75%/3.1 bits caught at
  AUC≈0.99): **CONFIRMED** — reproduced analytically, multi-seed.
- "Invisible to monitors" and "97.8% utility" as general properties:
  **REJECTED** — invisibility is an artifact of a V_perp-blind monitor
  plus planted near-zero clean tail energy (perp-energy AUC 1.000);
  utility collapses (cosine 0.86–0.89) once semantics occupy the tail,
  which is also the regime where the attack itself weakens.
- "Pincer / no escape": **overstated** — a real rate-vs-detection
  tradeoff; low-rate adaptive leakage (0.5–1.4 bits) persists at
  modest detection.

## Limits

Analytic linear attacker/receiver, not the target's co-trained MLPs
(numbers nonetheless land close); synthetic planted spectrum/semantics
mirroring the target, not real LLM hidden states; covert-bits estimator
assumes a binary symmetric channel; shift scenarios are stylized
(rotation/mean/tail-scale), not measured distribution shift from a real
model. Real-model claims in the target repo (SmolLM2/Qwen embedding
probes) were out of scope for this suite.
