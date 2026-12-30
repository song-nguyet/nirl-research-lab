"""NIRL v3.1 research domains: 16 structured domain definitions.

Each domain is plain data (dicts/lists, JSON-serialisable) with:
``methodology``, ``benchmark_protocols`` (name/protocol/metric),
``required_reviewers``, ``evidence_records`` (record types that must exist
before a verdict), ``acceptance_criteria`` (checkable, pre-registrable
statements) and ``falsification`` conditions. ``render_markdown()`` renders
the same data to the human-readable ``README.md`` in this package; the data
here is the source of truth, the markdown is generated, never hand-edited.
"""
from __future__ import annotations

import copy
import json
from typing import Any

SCHEMA_VERSION = "3.1"


def _d(id, name, scope, methodology, benchmarks, reviewers, evidence, acceptance, falsification):
    return {
        "id": id, "name": name, "scope": scope,
        "methodology": methodology,
        "benchmark_protocols": [
            {"name": n, "protocol": p, "metric": m} for n, p, m in benchmarks],
        "required_reviewers": reviewers,
        "evidence_records": evidence,
        "acceptance_criteria": acceptance,
        "falsification": falsification,
    }


DOMAINS: list[dict[str, Any]] = [
    _d("ai-ml", "AI/ML",
       "Models, training/inference methods, alignment and evaluation of ML systems.",
       ["Pin model weights + tokenizer + config by hash before any run",
        "Held-out split never used for tuning; report train/val/test provenance",
        "Baselines: strongest published open baseline at matched compute",
        "Multi-seed (>=3) with mean, sd and 95% CI; single-seed = INCONCLUSIVE"],
       [("held-out-task-suite", "Frozen held-out tasks, fixed decoding params, 3 seeds", "task score mean±95%CI vs baseline"),
        ("ablation", "Remove one claimed component at a time, all else identical", "delta score attributable to component"),
        ("contamination-check", "n-gram/embedding overlap of eval set vs training corpus", "overlap rate; >1% flags INVALID_RUN")],
       ["ml-methods reviewer", "statistics reviewer"],
       ["model card + weights hash", "dataset datasheet + split hashes", "raw per-seed results", "compute log (GPU-hours)"],
       ["Primary metric beats matched-compute baseline with 95% CI excluding 0",
        "Ablation shows claimed component contributes >0 with CI excluding 0",
        "No eval contamination above 1% overlap"],
       ["CI includes baseline", "gain vanishes under matched compute", "contamination found"]),
    _d("neuralese-cognitive", "Neuralese / cognitive architectures",
       "Latent-vector communication between agents, holographic binding, cognitive buses, world models (JEPA-class).",
       ["Separate synthetic-vector results (E1) from real-model embeddings (E2+); never merge",
        "Capacity claims state dimension d, codebook size, binding operator and decoder",
        "Privacy claims tested against Gram/dictionary, noise-probe and adaptive (Procrustes) attackers",
        "Cross-model transfer uses unseen data and reports Top-1/Top-5, not cosine alone"],
       [("capacity-sweep", "Sweep load K at fixed d, codebook >=256, >=3 seeds", "Top-1 retrieval vs K with CI"),
        ("attacker-suite", "Gram dictionary + sigma-noise probe + adaptive alignment attacker", "token identification rate vs 1/vocab chance"),
        ("cross-model-relay", "Encoder model A -> relay -> model B, unseen split", "Top-1/Top-5 of relayed vs direct baseline")],
       ["representation-learning reviewer", "privacy/security reviewer"],
       ["embedding provenance (model, layer, pooling)", "attacker code + seeds", "per-K raw retrieval counts"],
       ["Measured Top-1 at claimed K meets pre-registered threshold within CI",
        "Identification rate not significantly above chance for any privacy claim",
        "Relay Top-1 beats identity/no-relay baseline on unseen data"],
       ["attacker identifies >chance+3sd", "capacity collapses at claimed K on real embeddings"]),
    _d("mathematics-formal", "Mathematics / formal methods",
       "Theorems, proofs, formal verification (Lean/Coq-class), symbolic computation.",
       ["Statement formalised exactly as claimed; informal paraphrase is not evidence",
        "Proof checked by kernel (Lean/Coq) or independently re-derived symbolically",
        "Numeric claims verified at >=50-digit precision (mpmath-class) with error bounds",
        "Counterexample search (random + adversarial) before accepting universal claims"],
       [("kernel-check", "Full proof term checked by proof-assistant kernel, no sorry/admit", "kernel accept/reject + axiom list"),
        ("numeric-verification", "High-precision recomputation of every numeric constant", "max abs/rel error vs claimed value"),
        ("counterexample-search", "Randomised + boundary search over stated domain", "counterexample found or coverage count")],
       ["mathematician reviewer", "formal-methods reviewer"],
       ["formal statement file", "kernel version + axiom audit", "numeric verification script + output"],
       ["Kernel accepts proof with only standard axioms (no sorry)",
        "All numeric constants reproduce within stated tolerance",
        "No counterexample in >=10^5 sampled/boundary cases"],
       ["sorry/admit or extra axiom present", "counterexample found", "constant mismatch beyond tolerance"]),
    _d("physics-quantum", "Physics / quantum",
       "Quantum channels, Fisher geometry, gauge/RG models, Lindblad dynamics, AdS/CFT-inspired constructions.",
       ["Distinguish mathematical analogy from physical claim; label which is made",
        "Conservation laws and limits (classical/thermodynamic) checked analytically",
        "Simulations state Hilbert-space truncation and convergence in cutoff",
        "Compare against exact solution in solvable limit before trusting numerics"],
       [("solvable-limit", "Run model in exactly solvable regime, compare analytic result", "relative error vs exact"),
        ("cutoff-convergence", "Double truncation cutoff, rerun", "observable change < pre-registered tolerance"),
        ("conservation-audit", "Track energy/norm/charge over full evolution", "max drift")],
       ["physics reviewer", "numerical-methods reviewer"],
       ["derivation or reference for equations used", "cutoff/convergence table", "raw time series"],
       ["Solvable-limit error <1% (or pre-registered bound)",
        "Observables converge under cutoff doubling within tolerance",
        "Conservation drift below pre-registered bound"],
       ["no convergence in cutoff", "violates conservation/limiting case", "analogy presented as measurement"]),
    _d("photonic-optical", "Photonic / optical computing",
       "Optical interconnects, photonic accelerators, free-space/holographic optical processing.",
       ["Report end-to-end energy incl. laser, DAC/ADC and control electronics, not device-only",
        "Insertion loss, crosstalk and BER measured at stated wavelength/temperature",
        "Compare vs electronic baseline at same precision and throughput",
        "Fabrication claims require measured dies, not simulation-only (label E-level)"],
       [("link-budget", "Measured loss/noise budget source->detector at operating point", "BER / SNR vs spec"),
        ("energy-per-op", "Wall-plug energy per MAC/inference incl. converters", "pJ/op vs electronic baseline"),
        ("thermal-drift", "Sweep temperature over stated range, no recalibration", "accuracy/BER drift")],
       ["photonics reviewer", "hardware-systems reviewer"],
       ["measurement setup + instrument calibration", "raw BER/eye data", "power measurement method"],
       ["BER/accuracy meets spec at stated temperature range without recalibration",
        "End-to-end energy/op beats named electronic baseline at matched precision"],
       ["gain disappears when converters/control included", "spec only met at single temperature point"]),
    _d("cs-distributed", "CS / distributed systems",
       "Protocols, consensus, replication, distributed ML systems, message buses.",
       ["Safety/liveness properties stated formally before testing",
        "Fault injection: crash, partition, delay, Byzantine where claimed",
        "Linearizability/consistency checked with history checker (Jepsen/Porcupine-class)",
        "Throughput/latency reported with workload, node count, hardware, tail percentiles"],
       [("fault-injection", "Kill/partition nodes during load, verify invariants after heal", "invariant violations count"),
        ("history-check", "Record client histories, run linearizability checker", "checker verdict"),
        ("load-sweep", "Scale clients/nodes until saturation", "p50/p99 latency + throughput curve")],
       ["distributed-systems reviewer", "security reviewer if adversarial model claimed"],
       ["protocol spec + threat/fault model", "history logs", "load generator config + raw latencies"],
       ["No invariant violation under claimed fault model",
        "History checker accepts histories at claimed consistency level",
        "p99 latency within pre-registered bound at claimed load"],
       ["split-brain / lost acknowledged write", "checker rejects history", "tail latency unbounded under load"]),
    _d("cryptography-privacy", "Cryptography / privacy",
       "Protocols, AEAD/KEX, steganography, differential privacy, private inference.",
       ["Primitives validated against RFC/official test vectors first (necessary, not sufficient)",
        "Protocol analysed under explicit adversary model; unauthenticated default = finding",
        "Nonce/IV reuse, downgrade and MITM paths tested, not just happy path",
        "Privacy claims quantified: epsilon/delta for DP, identification rate for obfuscation",
        "Constant-time behaviour checked for secret-dependent branches"],
       [("rfc-vectors", "Official vectors for every primitive (7748/8439/5869-class)", "pass/fail per vector"),
        ("mitm-downgrade", "Active MITM without credentials; strip auth fields", "attack succeeds/blocks"),
        ("nonce-reuse", "Force nonce reuse, measure plaintext leakage", "recovered bytes / XOR leakage"),
        ("privacy-attack", "Dictionary/Gram/adaptive attacker on protected representation", "identification rate vs chance")],
       ["cryptography reviewer", "privacy reviewer"],
       ["adversary model statement", "vector test output", "attack transcripts", "key-management description"],
       ["All RFC vectors pass", "MITM/downgrade blocked by default configuration",
        "No nonce-reuse path reachable via public API",
        "Identification rate within chance+3sd, or DP epsilon as claimed"],
       ["unauthenticated handshake by default", "attack recovers plaintext/identity above chance"]),
    _d("robotics-embodied", "Robotics / embodied AI",
       "Manipulation, navigation, sim-to-real, embodied agents.",
       ["Sim results labelled sim; real-robot claims need real trials with failure count",
        "Success defined before trials; interventions counted as failures",
        "Report trials n, success rate with Wilson CI, and failure taxonomy",
        "Safety: e-stop, force limits and workspace constraints documented"],
       [("task-trials", ">=20 real trials per task, randomised initial conditions", "success rate + Wilson 95% CI"),
        ("sim-to-real-gap", "Same policy/task in sim and real", "success-rate delta"),
        ("perturbation", "Lighting/object-pose/sensor-noise perturbations", "success degradation curve")],
       ["robotics reviewer", "safety reviewer"],
       ["trial videos/logs incl. failures", "hardware + firmware versions", "intervention log"],
       ["Real success rate CI lower bound >= pre-registered threshold",
        "Zero safety-limit violations across trials"],
       ["success only in sim", "interventions hidden in success count", "safety violation"]),
    _d("hardware-accelerators", "Hardware GPU/NPU/FPGA/ASIC",
       "Accelerators, kernels, quantization on device, edge silicon.",
       ["Report device, clocks, thermals, driver/firmware and precision for every number",
        "Sustained (not burst) throughput over >=10 min; throttling disclosed",
        "Accuracy measured on-device at deployed precision, not host FP32 proxy",
        "Power measured at wall/rail with instrument named; TDP is not measurement"],
       [("sustained-throughput", "10-min sustained load, log clocks/temps", "tokens/s or TOPS sustained vs peak"),
        ("on-device-accuracy", "Full eval set executed on target device", "accuracy delta vs FP32 reference"),
        ("energy-per-inference", "Rail/wall power integrated over eval", "J/inference")],
       ["hardware reviewer", "ml-systems reviewer"],
       ["device + firmware identification", "thermal/clock logs", "power instrument + raw trace"],
       ["Sustained throughput within 10% of claimed (or pre-registered bound)",
        "On-device accuracy drop within pre-registered bound",
        "Energy/inference reproduced within 15%"],
       ["burst-only numbers", "accuracy from host simulation", "thermal throttling undisclosed"]),
    _d("hpc-scientific-computing", "Scientific computing / HPC",
       "Numerical solvers, PDE simulation, large-scale simulation and optimisation.",
       ["Convergence order verified against manufactured/exact solution",
        "Strong/weak scaling reported with efficiency, not speedup alone",
        "Floating-point reproducibility: reduction order and compiler flags recorded",
        "Error bars from grid refinement (Richardson) for headline quantities"],
       [("manufactured-solution", "Known exact solution, refine grid h, h/2, h/4", "observed convergence order vs theory"),
        ("scaling", "Strong scaling 1..N nodes fixed problem", "parallel efficiency curve"),
        ("grid-convergence", "Headline quantity on 3 grids", "Richardson extrapolated error")],
       ["numerical-analysis reviewer", "hpc-systems reviewer"],
       ["solver + compiler + flags", "grid/convergence tables", "scaling raw timings"],
       ["Observed order within 10% of theoretical order",
        "Headline quantity grid-error below pre-registered tolerance",
        "Parallel efficiency >= pre-registered floor at claimed scale"],
       ["wrong convergence order", "headline number moves beyond tolerance under refinement"]),
    _d("comp-bio-neuro", "Computational biology / neuroscience",
       "Neural data analysis, brain-computer interfaces, computational models of cognition/biology.",
       ["Human/animal data: ethics approval + consent basis recorded before analysis",
        "Subject-level splits (no trials from same subject in train and test)",
        "Decoding claims report chance level and permutation-test p-value",
        "Preprocessing pipeline frozen before test-set evaluation"],
       [("subject-heldout", "Leave-subjects-out cross-validation", "accuracy vs chance + permutation p"),
        ("permutation-test", ">=1000 label permutations, full pipeline rerun", "empirical p-value"),
        ("replication-cohort", "Independent cohort/dataset, frozen pipeline", "effect size replication")],
       ["neuroscience/biology reviewer", "statistics reviewer", "ethics reviewer for human data"],
       ["ethics/consent record reference", "subject split manifest", "permutation distribution"],
       ["Held-out-subject accuracy beats chance with permutation p<0.01",
        "Effect replicates in independent cohort within CI overlap"],
       ["trial-level leakage across subjects", "p-value from non-permuted pipeline", "no ethics record"]),
    _d("cybersecurity-adversarial", "Cybersecurity / adversarial ML",
       "Offensive/defensive security, adversarial examples, model extraction, jailbreaks.",
       ["Authorisation/scope documented; testing only on owned/permitted targets",
        "Attack success measured against defended system, not undefended strawman",
        "Adaptive attacker: defence-aware attack required before robustness claim",
        "Report attack budget (queries, perturbation norm, time) with every success rate"],
       [("adaptive-attack", "Defence-aware attack at stated budget", "attack success rate vs budget"),
        ("transfer-attack", "Attack crafted on surrogate, applied to target", "transfer success rate"),
        ("detection-eval", "Detector on held-out attack + benign traffic", "TPR at fixed FPR (state FPR)")],
       ["security reviewer", "ml reviewer for adversarial-ML claims"],
       ["scope/authorisation record", "attack code + budget log", "benign-traffic false-positive data"],
       ["Robustness holds under adaptive attack at pre-registered budget",
        "Detector TPR/FPR meets pre-registered operating point on held-out data"],
       ["only non-adaptive attack tested", "FPR unreported", "out-of-scope target tested"]),
    _d("energy-materials", "Energy / materials",
       "Batteries, materials discovery, energy systems, computational chemistry.",
       ["Computational predictions labelled as such until synthesised/measured",
        "DFT/simulation settings: functional, k-points, convergence thresholds recorded",
        "Experimental claims: replicates, controls, and instrument calibration",
        "Stability claims state conditions (temperature, humidity, cycles) and duration"],
       [("convergence-check", "Tighten cutoff/k-grid until property stable", "property change vs tolerance"),
        ("replicate-measurement", ">=3 independent samples/batches", "mean±sd of headline property"),
        ("cycling-stability", "Cycle/age under stated conditions to claimed lifetime", "retention % vs cycle/time")],
       ["materials/chemistry reviewer", "measurement reviewer"],
       ["simulation input files", "raw instrument data", "sample provenance + batch ids"],
       ["Property converged within pre-registered tolerance",
        "Replicate mean meets claim with sd reported",
        "Retention at claimed lifetime >= pre-registered floor"],
       ["single sample, no replicates", "unconverged simulation", "stability extrapolated beyond measured range"]),
    _d("data-science-statistics", "Data science / statistics",
       "Statistical inference, causal claims, forecasting, experimental design.",
       ["Estimand and analysis plan pre-registered before outcome data inspected",
        "Multiple-comparison correction stated; uncorrected p-values flagged",
        "Causal language only with identification strategy (RCT/IV/DiD-class) defended",
        "Effect sizes with CI reported alongside any p-value"],
       [("preregistered-analysis", "Execute frozen analysis plan on locked dataset", "effect estimate + 95% CI"),
        ("sensitivity", "Alternative specs/exclusions, pre-listed", "estimate stability range"),
        ("holdout-forecast", "Forecast evaluated on untouched future period", "error vs naive baseline")],
       ["statistics reviewer", "domain reviewer for causal claims"],
       ["pre-registration record", "data provenance + exclusion log", "analysis code + seed"],
       ["Primary CI excludes null (or pre-registered equivalence bound met)",
        "Conclusion stable across pre-listed sensitivity specs",
        "Forecast beats naive baseline on holdout"],
       ["HARKing / unregistered outcome switch", "causal claim from observational correlation alone"]),
    _d("software-engineering-pl", "Software engineering / programming languages",
       "Compilers, languages, runtimes, dev tools, software correctness/performance.",
       ["Correctness: test suite + property/fuzz testing; coverage of claimed feature",
        "Performance: benchmark harness with warmup, repetitions, and variance; same machine",
        "Compatibility claims tested against stated spec/version matrix",
        "Security-sensitive code (crypto/TLS parsers) needs fuzzing + audit note"],
       [("test-suite", "Upstream + new tests on clean checkout", "pass/fail counts, coverage of new code"),
        ("fuzzing", ">=1 CPU-hour fuzzing of parsers/inputs, seed corpus recorded", "crashes / sanitizer findings"),
        ("perf-benchmark", "Criterion/hyperfine-class harness, >=30 reps", "median + IQR vs baseline version")],
       ["software-engineering reviewer", "security reviewer for parsers/crypto"],
       ["commit SHA + build recipe", "test/fuzz logs", "benchmark raw samples"],
       ["All tests pass on clean checkout at pinned commit",
        "No crash/sanitizer finding in fuzz budget",
        "Performance claim reproduced within 10% median"],
       ["tests only pass with local patches", "fuzz crash unfixed", "benchmark without variance"]),
    _d("hci-edge-ai", "HCI / edge AI",
       "On-device AI UX, mobile/embedded deployment, human-centred evaluation.",
       ["Device matrix stated (SoC, RAM, OS); results per device, not flagship-only",
        "Latency measured end-to-end incl. model load; cold vs warm separated",
        "User claims need user study: n, tasks, success/time/error, consent",
        "Offline claims verified with radios off; network calls logged"],
       [("device-matrix", "Run full task suite on each claimed device class", "latency p50/p95 + success per device"),
        ("cold-start", "Process kill, cold launch to first result, 10 reps", "cold latency median/IQR"),
        ("offline-check", "Airplane mode + traffic log during full task", "network calls count = 0 for offline claim"),
        ("user-study", "Pre-registered tasks, >=8 participants for formative claims", "task success + time + errors")],
       ["hci reviewer", "mobile-systems reviewer"],
       ["device/OS inventory", "latency traces", "study protocol + consent record"],
       ["p95 latency within pre-registered bound on lowest claimed device",
        "Offline claim: zero network calls in traffic log",
        "User task success meets pre-registered threshold"],
       ["flagship-only results for low-end claim", "hidden network dependency", "anecdote presented as user evidence"]),
]

DOMAIN_IDS = [d["id"] for d in DOMAINS]
_BY_ID = {d["id"]: d for d in DOMAINS}


def get_domain(domain_id: str) -> dict[str, Any]:
    """Return a deep copy of one domain definition (KeyError if unknown)."""
    return copy.deepcopy(_BY_ID[domain_id])


def validate_domains(domains: list[dict[str, Any]] | None = None) -> list[str]:
    """Structural validation; returns a list of problems (empty = valid)."""
    domains = DOMAINS if domains is None else domains
    problems: list[str] = []
    ids = [d.get("id") for d in domains]
    if len(ids) != len(set(ids)):
        problems.append("duplicate domain ids")
    for d in domains:
        for field in ("id", "name", "scope", "methodology", "benchmark_protocols",
                      "required_reviewers", "evidence_records",
                      "acceptance_criteria", "falsification"):
            if not d.get(field):
                problems.append(f"{d.get('id')}: missing/empty {field}")
        for b in d.get("benchmark_protocols", []):
            if not all(b.get(k) for k in ("name", "protocol", "metric")):
                problems.append(f"{d.get('id')}: benchmark missing name/protocol/metric")
    json.dumps(domains)  # must stay JSON-serialisable
    return problems


def render_markdown(domains: list[dict[str, Any]] | None = None) -> str:
    domains = DOMAINS if domains is None else domains
    out = ["# NIRL v3.1 research domains", "",
           f"{len(domains)} domains. Generated from `nirl/domains/__init__.py` "
           "(`render_markdown()`); edit the data, not this file.", ""]
    for d in domains:
        out += [f"## {d['name']} (`{d['id']}`)", "", d["scope"], "", "### Methodology"]
        out += [f"- {m}" for m in d["methodology"]]
        out += ["", "### Benchmark protocols", "",
                "| Protocol | How | Metric |", "|---|---|---|"]
        out += [f"| {b['name']} | {b['protocol']} | {b['metric']} |"
                for b in d["benchmark_protocols"]]
        out += ["", "### Required reviewers", ""]
        out += [f"- {r}" for r in d["required_reviewers"]]
        out += ["", "### Evidence records required", ""]
        out += [f"- {e}" for e in d["evidence_records"]]
        out += ["", "### Acceptance criteria (pre-registrable, checkable)", ""]
        out += [f"- {a}" for a in d["acceptance_criteria"]]
        out += ["", "### Falsification conditions", ""]
        out += [f"- {f}" for f in d["falsification"]]
        out.append("")
    return "\n".join(out)


__all__ = ["DOMAINS", "DOMAIN_IDS", "SCHEMA_VERSION",
           "get_domain", "validate_domains", "render_markdown"]
