# NIRL v3.1 research domains

16 domains. Generated from `nirl/domains/__init__.py` (`render_markdown()`); edit the data, not this file.

## AI/ML (`ai-ml`)

Models, training/inference methods, alignment and evaluation of ML systems.

### Methodology
- Pin model weights + tokenizer + config by hash before any run
- Held-out split never used for tuning; report train/val/test provenance
- Baselines: strongest published open baseline at matched compute
- Multi-seed (>=3) with mean, sd and 95% CI; single-seed = INCONCLUSIVE

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| held-out-task-suite | Frozen held-out tasks, fixed decoding params, 3 seeds | task score mean±95%CI vs baseline |
| ablation | Remove one claimed component at a time, all else identical | delta score attributable to component |
| contamination-check | n-gram/embedding overlap of eval set vs training corpus | overlap rate; >1% flags INVALID_RUN |

### Required reviewers

- ml-methods reviewer
- statistics reviewer

### Evidence records required

- model card + weights hash
- dataset datasheet + split hashes
- raw per-seed results
- compute log (GPU-hours)

### Acceptance criteria (pre-registrable, checkable)

- Primary metric beats matched-compute baseline with 95% CI excluding 0
- Ablation shows claimed component contributes >0 with CI excluding 0
- No eval contamination above 1% overlap

### Falsification conditions

- CI includes baseline
- gain vanishes under matched compute
- contamination found

## Neuralese / cognitive architectures (`neuralese-cognitive`)

Latent-vector communication between agents, holographic binding, cognitive buses, world models (JEPA-class).

### Methodology
- Separate synthetic-vector results (E1) from real-model embeddings (E2+); never merge
- Capacity claims state dimension d, codebook size, binding operator and decoder
- Privacy claims tested against Gram/dictionary, noise-probe and adaptive (Procrustes) attackers
- Cross-model transfer uses unseen data and reports Top-1/Top-5, not cosine alone

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| capacity-sweep | Sweep load K at fixed d, codebook >=256, >=3 seeds | Top-1 retrieval vs K with CI |
| attacker-suite | Gram dictionary + sigma-noise probe + adaptive alignment attacker | token identification rate vs 1/vocab chance |
| cross-model-relay | Encoder model A -> relay -> model B, unseen split | Top-1/Top-5 of relayed vs direct baseline |

### Required reviewers

- representation-learning reviewer
- privacy/security reviewer

### Evidence records required

- embedding provenance (model, layer, pooling)
- attacker code + seeds
- per-K raw retrieval counts

### Acceptance criteria (pre-registrable, checkable)

- Measured Top-1 at claimed K meets pre-registered threshold within CI
- Identification rate not significantly above chance for any privacy claim
- Relay Top-1 beats identity/no-relay baseline on unseen data

### Falsification conditions

- attacker identifies >chance+3sd
- capacity collapses at claimed K on real embeddings

## Mathematics / formal methods (`mathematics-formal`)

Theorems, proofs, formal verification (Lean/Coq-class), symbolic computation.

### Methodology
- Statement formalised exactly as claimed; informal paraphrase is not evidence
- Proof checked by kernel (Lean/Coq) or independently re-derived symbolically
- Numeric claims verified at >=50-digit precision (mpmath-class) with error bounds
- Counterexample search (random + adversarial) before accepting universal claims

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| kernel-check | Full proof term checked by proof-assistant kernel, no sorry/admit | kernel accept/reject + axiom list |
| numeric-verification | High-precision recomputation of every numeric constant | max abs/rel error vs claimed value |
| counterexample-search | Randomised + boundary search over stated domain | counterexample found or coverage count |

### Required reviewers

- mathematician reviewer
- formal-methods reviewer

### Evidence records required

- formal statement file
- kernel version + axiom audit
- numeric verification script + output

### Acceptance criteria (pre-registrable, checkable)

- Kernel accepts proof with only standard axioms (no sorry)
- All numeric constants reproduce within stated tolerance
- No counterexample in >=10^5 sampled/boundary cases

### Falsification conditions

- sorry/admit or extra axiom present
- counterexample found
- constant mismatch beyond tolerance

## Physics / quantum (`physics-quantum`)

Quantum channels, Fisher geometry, gauge/RG models, Lindblad dynamics, AdS/CFT-inspired constructions.

### Methodology
- Distinguish mathematical analogy from physical claim; label which is made
- Conservation laws and limits (classical/thermodynamic) checked analytically
- Simulations state Hilbert-space truncation and convergence in cutoff
- Compare against exact solution in solvable limit before trusting numerics

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| solvable-limit | Run model in exactly solvable regime, compare analytic result | relative error vs exact |
| cutoff-convergence | Double truncation cutoff, rerun | observable change < pre-registered tolerance |
| conservation-audit | Track energy/norm/charge over full evolution | max drift |

### Required reviewers

- physics reviewer
- numerical-methods reviewer

### Evidence records required

- derivation or reference for equations used
- cutoff/convergence table
- raw time series

### Acceptance criteria (pre-registrable, checkable)

- Solvable-limit error <1% (or pre-registered bound)
- Observables converge under cutoff doubling within tolerance
- Conservation drift below pre-registered bound

### Falsification conditions

- no convergence in cutoff
- violates conservation/limiting case
- analogy presented as measurement

## Photonic / optical computing (`photonic-optical`)

Optical interconnects, photonic accelerators, free-space/holographic optical processing.

### Methodology
- Report end-to-end energy incl. laser, DAC/ADC and control electronics, not device-only
- Insertion loss, crosstalk and BER measured at stated wavelength/temperature
- Compare vs electronic baseline at same precision and throughput
- Fabrication claims require measured dies, not simulation-only (label E-level)

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| link-budget | Measured loss/noise budget source->detector at operating point | BER / SNR vs spec |
| energy-per-op | Wall-plug energy per MAC/inference incl. converters | pJ/op vs electronic baseline |
| thermal-drift | Sweep temperature over stated range, no recalibration | accuracy/BER drift |

### Required reviewers

- photonics reviewer
- hardware-systems reviewer

### Evidence records required

- measurement setup + instrument calibration
- raw BER/eye data
- power measurement method

### Acceptance criteria (pre-registrable, checkable)

- BER/accuracy meets spec at stated temperature range without recalibration
- End-to-end energy/op beats named electronic baseline at matched precision

### Falsification conditions

- gain disappears when converters/control included
- spec only met at single temperature point

## CS / distributed systems (`cs-distributed`)

Protocols, consensus, replication, distributed ML systems, message buses.

### Methodology
- Safety/liveness properties stated formally before testing
- Fault injection: crash, partition, delay, Byzantine where claimed
- Linearizability/consistency checked with history checker (Jepsen/Porcupine-class)
- Throughput/latency reported with workload, node count, hardware, tail percentiles

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| fault-injection | Kill/partition nodes during load, verify invariants after heal | invariant violations count |
| history-check | Record client histories, run linearizability checker | checker verdict |
| load-sweep | Scale clients/nodes until saturation | p50/p99 latency + throughput curve |

### Required reviewers

- distributed-systems reviewer
- security reviewer if adversarial model claimed

### Evidence records required

- protocol spec + threat/fault model
- history logs
- load generator config + raw latencies

### Acceptance criteria (pre-registrable, checkable)

- No invariant violation under claimed fault model
- History checker accepts histories at claimed consistency level
- p99 latency within pre-registered bound at claimed load

### Falsification conditions

- split-brain / lost acknowledged write
- checker rejects history
- tail latency unbounded under load

## Cryptography / privacy (`cryptography-privacy`)

Protocols, AEAD/KEX, steganography, differential privacy, private inference.

### Methodology
- Primitives validated against RFC/official test vectors first (necessary, not sufficient)
- Protocol analysed under explicit adversary model; unauthenticated default = finding
- Nonce/IV reuse, downgrade and MITM paths tested, not just happy path
- Privacy claims quantified: epsilon/delta for DP, identification rate for obfuscation
- Constant-time behaviour checked for secret-dependent branches

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| rfc-vectors | Official vectors for every primitive (7748/8439/5869-class) | pass/fail per vector |
| mitm-downgrade | Active MITM without credentials; strip auth fields | attack succeeds/blocks |
| nonce-reuse | Force nonce reuse, measure plaintext leakage | recovered bytes / XOR leakage |
| privacy-attack | Dictionary/Gram/adaptive attacker on protected representation | identification rate vs chance |

### Required reviewers

- cryptography reviewer
- privacy reviewer

### Evidence records required

- adversary model statement
- vector test output
- attack transcripts
- key-management description

### Acceptance criteria (pre-registrable, checkable)

- All RFC vectors pass
- MITM/downgrade blocked by default configuration
- No nonce-reuse path reachable via public API
- Identification rate within chance+3sd, or DP epsilon as claimed

### Falsification conditions

- unauthenticated handshake by default
- attack recovers plaintext/identity above chance

## Robotics / embodied AI (`robotics-embodied`)

Manipulation, navigation, sim-to-real, embodied agents.

### Methodology
- Sim results labelled sim; real-robot claims need real trials with failure count
- Success defined before trials; interventions counted as failures
- Report trials n, success rate with Wilson CI, and failure taxonomy
- Safety: e-stop, force limits and workspace constraints documented

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| task-trials | >=20 real trials per task, randomised initial conditions | success rate + Wilson 95% CI |
| sim-to-real-gap | Same policy/task in sim and real | success-rate delta |
| perturbation | Lighting/object-pose/sensor-noise perturbations | success degradation curve |

### Required reviewers

- robotics reviewer
- safety reviewer

### Evidence records required

- trial videos/logs incl. failures
- hardware + firmware versions
- intervention log

### Acceptance criteria (pre-registrable, checkable)

- Real success rate CI lower bound >= pre-registered threshold
- Zero safety-limit violations across trials

### Falsification conditions

- success only in sim
- interventions hidden in success count
- safety violation

## Hardware GPU/NPU/FPGA/ASIC (`hardware-accelerators`)

Accelerators, kernels, quantization on device, edge silicon.

### Methodology
- Report device, clocks, thermals, driver/firmware and precision for every number
- Sustained (not burst) throughput over >=10 min; throttling disclosed
- Accuracy measured on-device at deployed precision, not host FP32 proxy
- Power measured at wall/rail with instrument named; TDP is not measurement

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| sustained-throughput | 10-min sustained load, log clocks/temps | tokens/s or TOPS sustained vs peak |
| on-device-accuracy | Full eval set executed on target device | accuracy delta vs FP32 reference |
| energy-per-inference | Rail/wall power integrated over eval | J/inference |

### Required reviewers

- hardware reviewer
- ml-systems reviewer

### Evidence records required

- device + firmware identification
- thermal/clock logs
- power instrument + raw trace

### Acceptance criteria (pre-registrable, checkable)

- Sustained throughput within 10% of claimed (or pre-registered bound)
- On-device accuracy drop within pre-registered bound
- Energy/inference reproduced within 15%

### Falsification conditions

- burst-only numbers
- accuracy from host simulation
- thermal throttling undisclosed

## Scientific computing / HPC (`hpc-scientific-computing`)

Numerical solvers, PDE simulation, large-scale simulation and optimisation.

### Methodology
- Convergence order verified against manufactured/exact solution
- Strong/weak scaling reported with efficiency, not speedup alone
- Floating-point reproducibility: reduction order and compiler flags recorded
- Error bars from grid refinement (Richardson) for headline quantities

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| manufactured-solution | Known exact solution, refine grid h, h/2, h/4 | observed convergence order vs theory |
| scaling | Strong scaling 1..N nodes fixed problem | parallel efficiency curve |
| grid-convergence | Headline quantity on 3 grids | Richardson extrapolated error |

### Required reviewers

- numerical-analysis reviewer
- hpc-systems reviewer

### Evidence records required

- solver + compiler + flags
- grid/convergence tables
- scaling raw timings

### Acceptance criteria (pre-registrable, checkable)

- Observed order within 10% of theoretical order
- Headline quantity grid-error below pre-registered tolerance
- Parallel efficiency >= pre-registered floor at claimed scale

### Falsification conditions

- wrong convergence order
- headline number moves beyond tolerance under refinement

## Computational biology / neuroscience (`comp-bio-neuro`)

Neural data analysis, brain-computer interfaces, computational models of cognition/biology.

### Methodology
- Human/animal data: ethics approval + consent basis recorded before analysis
- Subject-level splits (no trials from same subject in train and test)
- Decoding claims report chance level and permutation-test p-value
- Preprocessing pipeline frozen before test-set evaluation

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| subject-heldout | Leave-subjects-out cross-validation | accuracy vs chance + permutation p |
| permutation-test | >=1000 label permutations, full pipeline rerun | empirical p-value |
| replication-cohort | Independent cohort/dataset, frozen pipeline | effect size replication |

### Required reviewers

- neuroscience/biology reviewer
- statistics reviewer
- ethics reviewer for human data

### Evidence records required

- ethics/consent record reference
- subject split manifest
- permutation distribution

### Acceptance criteria (pre-registrable, checkable)

- Held-out-subject accuracy beats chance with permutation p<0.01
- Effect replicates in independent cohort within CI overlap

### Falsification conditions

- trial-level leakage across subjects
- p-value from non-permuted pipeline
- no ethics record

## Cybersecurity / adversarial ML (`cybersecurity-adversarial`)

Offensive/defensive security, adversarial examples, model extraction, jailbreaks.

### Methodology
- Authorisation/scope documented; testing only on owned/permitted targets
- Attack success measured against defended system, not undefended strawman
- Adaptive attacker: defence-aware attack required before robustness claim
- Report attack budget (queries, perturbation norm, time) with every success rate

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| adaptive-attack | Defence-aware attack at stated budget | attack success rate vs budget |
| transfer-attack | Attack crafted on surrogate, applied to target | transfer success rate |
| detection-eval | Detector on held-out attack + benign traffic | TPR at fixed FPR (state FPR) |

### Required reviewers

- security reviewer
- ml reviewer for adversarial-ML claims

### Evidence records required

- scope/authorisation record
- attack code + budget log
- benign-traffic false-positive data

### Acceptance criteria (pre-registrable, checkable)

- Robustness holds under adaptive attack at pre-registered budget
- Detector TPR/FPR meets pre-registered operating point on held-out data

### Falsification conditions

- only non-adaptive attack tested
- FPR unreported
- out-of-scope target tested

## Energy / materials (`energy-materials`)

Batteries, materials discovery, energy systems, computational chemistry.

### Methodology
- Computational predictions labelled as such until synthesised/measured
- DFT/simulation settings: functional, k-points, convergence thresholds recorded
- Experimental claims: replicates, controls, and instrument calibration
- Stability claims state conditions (temperature, humidity, cycles) and duration

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| convergence-check | Tighten cutoff/k-grid until property stable | property change vs tolerance |
| replicate-measurement | >=3 independent samples/batches | mean±sd of headline property |
| cycling-stability | Cycle/age under stated conditions to claimed lifetime | retention % vs cycle/time |

### Required reviewers

- materials/chemistry reviewer
- measurement reviewer

### Evidence records required

- simulation input files
- raw instrument data
- sample provenance + batch ids

### Acceptance criteria (pre-registrable, checkable)

- Property converged within pre-registered tolerance
- Replicate mean meets claim with sd reported
- Retention at claimed lifetime >= pre-registered floor

### Falsification conditions

- single sample, no replicates
- unconverged simulation
- stability extrapolated beyond measured range

## Data science / statistics (`data-science-statistics`)

Statistical inference, causal claims, forecasting, experimental design.

### Methodology
- Estimand and analysis plan pre-registered before outcome data inspected
- Multiple-comparison correction stated; uncorrected p-values flagged
- Causal language only with identification strategy (RCT/IV/DiD-class) defended
- Effect sizes with CI reported alongside any p-value

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| preregistered-analysis | Execute frozen analysis plan on locked dataset | effect estimate + 95% CI |
| sensitivity | Alternative specs/exclusions, pre-listed | estimate stability range |
| holdout-forecast | Forecast evaluated on untouched future period | error vs naive baseline |

### Required reviewers

- statistics reviewer
- domain reviewer for causal claims

### Evidence records required

- pre-registration record
- data provenance + exclusion log
- analysis code + seed

### Acceptance criteria (pre-registrable, checkable)

- Primary CI excludes null (or pre-registered equivalence bound met)
- Conclusion stable across pre-listed sensitivity specs
- Forecast beats naive baseline on holdout

### Falsification conditions

- HARKing / unregistered outcome switch
- causal claim from observational correlation alone

## Software engineering / programming languages (`software-engineering-pl`)

Compilers, languages, runtimes, dev tools, software correctness/performance.

### Methodology
- Correctness: test suite + property/fuzz testing; coverage of claimed feature
- Performance: benchmark harness with warmup, repetitions, and variance; same machine
- Compatibility claims tested against stated spec/version matrix
- Security-sensitive code (crypto/TLS parsers) needs fuzzing + audit note

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| test-suite | Upstream + new tests on clean checkout | pass/fail counts, coverage of new code |
| fuzzing | >=1 CPU-hour fuzzing of parsers/inputs, seed corpus recorded | crashes / sanitizer findings |
| perf-benchmark | Criterion/hyperfine-class harness, >=30 reps | median + IQR vs baseline version |

### Required reviewers

- software-engineering reviewer
- security reviewer for parsers/crypto

### Evidence records required

- commit SHA + build recipe
- test/fuzz logs
- benchmark raw samples

### Acceptance criteria (pre-registrable, checkable)

- All tests pass on clean checkout at pinned commit
- No crash/sanitizer finding in fuzz budget
- Performance claim reproduced within 10% median

### Falsification conditions

- tests only pass with local patches
- fuzz crash unfixed
- benchmark without variance

## HCI / edge AI (`hci-edge-ai`)

On-device AI UX, mobile/embedded deployment, human-centred evaluation.

### Methodology
- Device matrix stated (SoC, RAM, OS); results per device, not flagship-only
- Latency measured end-to-end incl. model load; cold vs warm separated
- User claims need user study: n, tasks, success/time/error, consent
- Offline claims verified with radios off; network calls logged

### Benchmark protocols

| Protocol | How | Metric |
|---|---|---|
| device-matrix | Run full task suite on each claimed device class | latency p50/p95 + success per device |
| cold-start | Process kill, cold launch to first result, 10 reps | cold latency median/IQR |
| offline-check | Airplane mode + traffic log during full task | network calls count = 0 for offline claim |
| user-study | Pre-registered tasks, >=8 participants for formative claims | task success + time + errors |

### Required reviewers

- hci reviewer
- mobile-systems reviewer

### Evidence records required

- device/OS inventory
- latency traces
- study protocol + consent record

### Acceptance criteria (pre-registrable, checkable)

- p95 latency within pre-registered bound on lowest claimed device
- Offline claim: zero network calls in traffic log
- User task success meets pre-registered threshold

### Falsification conditions

- flagship-only results for low-end claim
- hidden network dependency
- anecdote presented as user evidence
