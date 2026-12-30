# benchmarks/jepa_neuralese — independent Phase-2 benchmark

Independent reimplementation (pure numpy, hand-written gradients/Adam) of the
core claims of `jepa-neuralese` at commit
`48c427101d109414efa7862269477456a4150c63`, written from `CLAIMS.md` /
`NEGATIVE_RESULTS.md`, **not** copied from the audited Rust code and not
executing it (no `cargo`/PyTorch in this environment — checked 2026-12-30).
Evidence level **E1: synthetic toy systems only**.

Run (from NIRL repo root, ~2m42s on this VM):

```bash
~/workspace/nirl/venv/bin/python -m benchmarks.jepa_neuralese.jepa_suite
```

`jepa_suite.run_all()` returns a JSON-serializable dict with per-seed values.
Fixed seeds: SJ-1 seeds 0–9; encoder/probe/collapse seeds 0–7; pendulum
seeds 0–7 (internal RNG offsets recorded in code).

## Suite and measured results (2026-12-30)

### (a) SJ-1 algebra — whitened predictor singular values = canonical correlations
Correlated latent-factor data (n=4000, dims 6/5, latent 4), 10 seeds.
Mean canonical correlations ρ ≈ [0.878, 0.729, 0.567, 0.287, 0.023].

| quantity | mean ± std |
|---|---|
| max \|singular values of two-sided-whitened OLS predictor − ρ\| | **3.5e-15** |
| same, unwhitened predictor (control) | 0.462 ± 0.215 |

**Verdict: CONFIRMED** — but it is an algebraic identity (whitened OLS
predictor = whitened cross-covariance, whose singular values define CCA),
not an empirical property of learned encoders.

### (b) SJ-1b/T9 — nonlinear encoder vs CCA oracle (content = one-hot class + position)
MLP encoder 16-64-16 (tanh) trained VICReg-style (invariance/variance/
covariance weights 25/25/1, Adam lr 3e-3, 300 full-batch epochs, nuisance
view = brightness U[0.8,1.2] + N(0,0.15); n_train=2048), CCA scored on a
disjoint held-out batch (n=2048), 8 seeds. Note: this is VICReg, whereas the
audited repo trains an EMA-target JEPA — same claim family, different loss.

| rho_sum_top4 (held-out) | mean ± std |
|---|---|
| learned encoder, clean eval sprites | 3.9998 ± 0.0001 |
| oracle CCA, raw clean pixels | 3.9999 ± 0.0000 |
| gap (clean) | 0.0001 ± 0.0000 |
| **untrained encoder control (clean)** | **3.9996 ± 0.0002** |
| **random projection control (clean)** | **3.9990 ± 0.0014** |
| learned encoder, **noisy** eval view | **3.6629 ± 0.0644** |
| oracle CCA, raw noisy pixels | 3.4222 ± 0.0148 |

**Verdict: CONFIRMED weakly on the toy, with a metric caveat.** The clean
T9-style metric saturates: only 16 distinct clean sprites exist
(4 classes × 2×2 offsets) and with d_emb=16 almost any injective embedding —
including untrained/random ones — reaches rho_sum≈4, so a clean gap such as
the repo's 0.032 is not by itself evidence of learning. Under the
discriminative noisy-eval variant the trained encoder (3.663) clearly beats
the raw-pixel oracle (3.422), i.e. it does learn nuisance-invariant content.

### (c) Representation quality — held-out linear probe (ridge, closed form)
Probe fit on train embeddings, scored on held-out batch; chance = 0.25.

| features | accuracy mean ± std |
|---|---|
| learned representation | 1.0000 ± 0.0000 |
| raw pixels | 1.0000 ± 0.0000 |
| untrained encoder | 0.9850 ± 0.0425 |
| random projection | 0.9697 ± 0.0326 |

Toy is saturated (16 patterns); learned features do not beat raw pixels here.

### (d) Pendulum predictors — MLP vs linear vs EDMD; SJ-3/T4 metric
Dynamics `omega += (a − 0.5·sin(theta))·dt`, `theta += omega·dt`, dt=0.1,
a ~ U[−2,2] iid, obs = [sin, cos, omega] (fully observable). 12,000 train
transitions/seed; held-out rollout RMSE over 200 trajectories × 25 steps,
8 seeds. EDMD dictionary = repo's lifted basis
`[sin,cos,omega,sin·cos,sin²,cos²,omega²,sin·omega,cos·omega,1]` + action.
MLP predictor 4-64-3 trained on state deltas (4000 Adam steps, batch 256).

| rollout RMSE | h=1 | h=5 | h=10 | h=25 |
|---|---|---|---|---|
| linear ridge | 0.0680±0.0021 | 0.3281±0.0102 | 0.5952±0.0163 | 0.8460±0.0238 |
| EDMD lifted | 0.0076±0.0002 | 0.0249±0.0008 | 0.0469±0.0018 | 0.1364±0.0136 |
| MLP predictor | **0.0037±0.0006** | **0.0135±0.0017** | **0.0254±0.0034** | **0.0797±0.0169** |

SJ-3/T4 metric: leading canonical correlation of ([sin,cos]_t, [sin,cos]_{t+1})
= **0.9917 ± 0.0006**; relative error vs the repo's analytic reference 0.995
= **0.0033 ± 0.0006** (repo reports 0.00237). EDMD leading eigenvalue
magnitude = 1.0003 ± 0.0006.

**Verdict SJ-3: CONFIRMED numerically, reference caveat.** The exact Jacobian
of the semi-implicit Euler step at theta=omega=0 is
`[[1−0.5·dt², dt], [−0.5·dt, 1]]` with det=1, so |eigenvalue| = 1 exactly —
matching our EDMD eigenvalue (1.0003). The repo reference 0.995 = 1−0.5·dt²
is the (1,1) Jacobian entry, an approximation; rho≈0.992 near it does not by
itself verify a Koopman eigenvalue. Also note the MLP predictor beats EDMD at
every horizon here, so a spectral/EDMD world model has no prediction
advantage over MLP on this system (relevant to SJ-5's premise).

### (e) SJ-2 collapse check — with vs without variance/covariance regularization
Same seeds/init/data as (b); ablation = invariance loss only.

| held-out embeddings | effective rank | spectral entropy | mean per-dim std |
|---|---|---|---|
| with var+cov reg | 8.95 ± 0.29 | 2.19 ± 0.03 | 1.004 ± 0.003 |
| invariance only | 7.57 ± 0.28 | 2.02 ± 0.04 | **0.0069 ± 0.0008** |

**Verdict SJ-2: INCONCLUSIVE / partial.** Variance regularization clearly
prevents collapse (per-dim std collapses ~145× without it), but spectral
entropy/effective rank are nearly blind to this *scale* collapse
(ER 8.95 → 7.57 while std → 0.007), because they normalize the spectrum.
Entropy alone is not a sufficient collapse detector; it must be paired with
a variance-scale statistic.

## Claims not tested here
- **SJ-4** (residual latent alignment, already refuted in-repo on 50 seeds):
  not reimplemented → **INCONCLUSIVE** from this suite.
- **SJ-5 / planning T11–T20** (spectral planner vs MLP-MPC): no CEM planner
  reimplemented → **INCONCLUSIVE**; indirectly, (d) shows EDMD prediction
  does not beat an MLP predictor, consistent with the repo's own negative
  planning results.

## Limits
- E1 synthetic only: 16 sprite patterns, one pendulum; nothing here is
  evidence about real data or "neuralese".
- Independent reimplementation, not the original Rust code: VICReg instead
  of EMA-JEPA, fully-observable pendulum state, iid random actions, our own
  hyperparameters. Numbers are comparable in kind, not exact reproductions
  of repo telemetry.
- No cargo/PyTorch available, so repo tests/telemetry were not re-run.
- 8–10 seeds per component; std reported, no significance tests.
