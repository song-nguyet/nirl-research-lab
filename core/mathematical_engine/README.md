# core/mathematical_engine (NIRL V2)

Lightweight numeric verification of formulas with numpy — **not** a
computer-algebra system and not a proof engine.

- `verify_formula` / `check_identity`: compare an implementation against an
  independent reference over sampled inputs; report max abs/rel error.
- `boundary_sweep`: evaluate at 0, ±1, extremes, singularities; finiteness
  per point is data, exceptions are recorded, not raised.
- `numerical_stability` / `jacobian_fd` / `lipschitz_estimate`: local
  conditioning via central-difference Jacobians.
- `propagate_error_linear` / `propagate_error_mc`: first-order and
  Monte-Carlo input-error propagation.
- `fit_complexity` / `measure_complexity`: empirical complexity exponent
  from log-log regression (timing on a shared VM is noisy — indicative).

A numeric pass over samples is evidence, not proof. Finite-domain claims
(e.g. Heyting-algebra axioms on a 3-element chain) are verified
exhaustively in `benchmarks/phase34/`.
