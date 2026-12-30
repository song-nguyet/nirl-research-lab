"""NIRL Omega: 30 multidisciplinary research institutes (spec Omega3).

Each institute is structured data: scope, target scale, methodology,
benchmark protocol, required reviewers, acceptance criteria and a falsification
condition. These are protocols and governance, NOT claims that NIRL operates
wet labs / telescopes / accelerators: execution capability per institute is
recorded honestly in `execution_capability` (simulation_e1 / data_federation /
not_run) and enforced by tests.
"""
from __future__ import annotations

# id, name, scale, scope, methods, benchmark, falsification, capability
_RAW = [
 ("fundamental-science","Fundamental Science","all","Cross-domain foundations, measurement theory, constants",
  ["Dimensional analysis of every claimed law","Uncertainty budget before any fit"],
  "constants-consistency: CODATA-style value+uncertainty, no point-value claims",
  "A claimed constant disagrees with reference beyond combined uncertainty","data_federation"),
 ("quantum-physics","Quantum Physics","microscopic","Quantum states, entanglement, measurement",
  ["State-vector/density-matrix simulation labelled SIMULATION","Bell/CHSH with local-hidden-variable baseline"],
  "chsh-simulation: S vs classical bound 2, Tsirelson 2.828 cap",
  "Simulated S exceeds Tsirelson bound => implementation bug, claim rejected","simulation_e1"),
 ("particle-physics","Particle Physics","subatomic","Collider data, cross-sections, detector effects",
  ["Open-data only (CERN Open Data)","Blinded signal region until selection frozen"],
  "open-data-reanalysis: yields with Poisson errors vs published",
  "Excess vanishes under systematic variation => no discovery claim","data_federation"),
 ("relativity","Relativity","macroscopic-cosmic","GR/SR tests, geodesics, gravitational waves",
  ["Geodesic integration with conservation checks","PN approximation error stated"],
  "orbit-precession: conserved E/L drift bounded and reported",
  "Conservation drift exceeds tolerance => numerical result invalid","simulation_e1"),
 ("mathematics","Mathematics","abstract","Proofs, conjectures, numerical verification",
  ["Separate formal proof / numerical evidence / conjecture","Counterexample search before proof attempt"],
  "conjecture-check: finite verification never labelled proof",
  "One counterexample refutes the universal claim","simulation_e1"),
 ("cosmology","Cosmology","cosmic","Expansion history, CMB, dark sector",
  ["Friedmann integration with stated Omega priors","Degeneracies reported, not hidden"],
  "friedmann-consistency: H(z) vs analytic limits (matter/Lambda eras)",
  "Model H(z) incompatible with anchored data within uncertainties","simulation_e1"),
 ("atomic-science","Atomic Science","atomic","Spectra, atomic structure, precision measurement",
  ["Level energies with uncertainty","Selection rules checked before assignment"],
  "spectral-assignment: residuals vs line-position uncertainty",
  "Unassigned lines above noise floor => model incomplete","data_federation"),
 ("chemistry","Chemistry","molecular","Reactions, kinetics, thermodynamics",
  ["Mass/charge balance enforced","Rate laws fit with residual diagnostics"],
  "kinetics-fit: Arrhenius parameters with CI, not point values",
  "Residual structure rejects the assumed mechanism","simulation_e1"),
 ("materials-science","Materials Science","condensed","Phases, defects, electronic structure",
  ["Convergence in cutoff/k-points documented","Functional dependence stated"],
  "phase-stability: energy ordering robust across settings",
  "Ordering flips under converged settings => claim withdrawn","simulation_e1"),
 ("photonics","Photonics","optical","Interference, waveguides, optical computing",
  ["Wave-optics simulation labelled SIMULATION","Loss budget per component"],
  "interference-visibility: fringe visibility vs coherence model",
  "Measured/simulated visibility below model beyond tolerance","simulation_e1"),
 ("energy-systems","Energy Systems","macroscopic","Storage, grids, conversion efficiency",
  ["Full energy balance, no free-energy accounting gaps","Round-trip efficiency with auxiliaries"],
  "efficiency-audit: input=output+losses within meter uncertainty",
  "Balance fails to close => efficiency claim invalid","simulation_e1"),
 ("molecular-biology","Molecular Biology","molecular","Proteins, pathways, sequence analysis",
  ["Public databases with license+version (UniProt)","Multiple-testing correction mandatory"],
  "sequence-annotation: hits with E-values, not raw matches",
  "Hits lose significance after correction => no annotation claim","data_federation"),
 ("genetics","Genetics","molecular-population","Variants, inheritance, population genetics",
  ["Hardy-Weinberg/null models as baselines","Ancestry confounding declared"],
  "association-null: genomic inflation factor reported",
  "Signal explained by stratification => association rejected","simulation_e1"),
 ("neuroscience","Neuroscience","cellular-systems","Neurons, circuits, neural coding",
  ["Spiking models labelled SIMULATION","No consciousness claims from toy models"],
  "lif-neuron: firing rate vs analytic threshold curve",
  "Rate curve deviates from analytic solution beyond tolerance","simulation_e1"),
 ("biotechnology","Biotechnology","molecular-organism","Assays, bioprocess, biosafety-gated work",
  ["Biosafety review gate before any protocol","No pathogen/enhancement work in NIRL scope"],
  "assay-validation: LOD/LOQ with blanks and replicates",
  "Blank signal overlaps sample => assay not validated","not_run"),
 ("evolutionary-science","Evolutionary Science","population-geological","Selection, drift, phylogenetics",
  ["Neutral drift null model always fitted","Fossil/molecular clock uncertainty propagated"],
  "selection-vs-drift: likelihood ratio vs neutral baseline",
  "Neutral model not rejected => no selection claim","simulation_e1"),
 ("artificial-intelligence","Artificial Intelligence","computational","ML models, evaluation, alignment",
  ["Held-out data, strong baselines, multi-seed","Contamination checks before benchmark claims"],
  "held-out-eval: mean+-95%CI vs strongest open baseline",
  "Advantage inside CI or leakage found => claim rejected","simulation_e1"),
 ("agi-research","AGI Research","computational","General capability claims, agent evaluation",
  ["Operational definitions required; 'AGI' alone is NOT_TESTABLE_YET","Task suites frozen before runs"],
  "agent-suite: success rate vs trivial+conventional baselines",
  "No operational criterion met => no AGI claim recorded","simulation_e1"),
 ("cognitive-science","Cognitive Science","human-systems","Cognition, behaviour, human-subject ethics gate",
  ["Human-subject work requires ethics approval record","Preregistration for behavioural claims"],
  "behavioural-prereg: primary endpoint fixed before data",
  "Endpoint changed post-hoc without record => result invalid","not_run"),
 ("neuralese-research","Neuralese Research","computational","The 16 Neuralese repositories, read-only",
  ["Original repos read-only, commit SHA + manifest per audit","E4 only by unaffiliated party"],
  "claim-audit: verdict traceable to signed evidence record",
  "Claim fails its preregistered falsification condition","simulation_e1"),
 ("robotics","Robotics","macroscopic","Kinematics, control, embodied agents",
  ["Simulation labelled SIMULATION; hardware claims need hardware","Stability margins reported"],
  "control-stability: settling/overshoot vs analytic prediction",
  "Closed loop unstable under stated perturbations => claim rejected","simulation_e1"),
 ("computer-science","Computer Science","computational","Algorithms, systems, programming languages",
  ["Complexity claims with measured scaling","Correctness: proof or property tests, labelled"],
  "scaling-fit: measured exponent vs claimed complexity",
  "Exponent CI excludes claimed class => complexity claim rejected","simulation_e1"),
 ("quantum-computing","Quantum Computing","microscopic-computational","Qubits, circuits, error correction",
  ["Noisy simulation with stated error model","Classical baseline at matched problem size"],
  "circuit-fidelity: output distribution vs ideal, TVD reported",
  "No advantage over classical baseline => speedup claim rejected","simulation_e1"),
 ("distributed-computing","Distributed Computing","systems","Consensus, replication, fault tolerance",
  ["Fault injection, not just happy path","CAP/FLP limits stated in every claim"],
  "partition-test: safety preserved under network partition",
  "Safety invariant violated under partition => protocol rejected","simulation_e1"),
 ("semiconductor-engineering","Semiconductor Engineering","device","Devices, fabrication, yield",
  ["No fab access: literature/data analysis only","Process variation included in models"],
  "device-model: I-V fit residuals vs measurement uncertainty",
  "Model cannot fit within uncertainty => model rejected","not_run"),
 ("high-performance-computing","High Performance Computing","systems","Clusters, accelerators, performance engineering",
  ["Report hardware, driver, runtime, watts where measurable","Roofline position stated"],
  "roofline: achieved GFLOPS/BW vs measured ceilings",
  "Claimed throughput above measured ceiling => claim rejected","simulation_e1"),
 ("geophysics","Geophysics","planetary","Seismology, geodesy, Earth interior",
  ["Open seismic/geodetic data with provenance","Inversion non-uniqueness reported"],
  "inversion-check: data misfit vs noise level, not just model fit",
  "Alternative models fit equally => unique-structure claim rejected","data_federation"),
 ("climate-science","Climate Science","planetary","Atmosphere, oceans, climate models",
  ["NOAA/open data with version+license","Internal variability separated from forced signal"],
  "trend-detection: trend CI with autocorrelation-aware errors",
  "Trend inside internal-variability envelope => detection rejected","data_federation"),
 ("oceanography","Oceanography","planetary","Ocean circulation, biogeochemistry",
  ["Argo/NOAA open data provenance","Sampling bias declared"],
  "heat-content: integral with mapping uncertainty",
  "Signal below mapping uncertainty => no change claim","data_federation"),
 ("planetary-science","Planetary Science","planetary","Planets, moons, small bodies, missions",
  ["NASA/ESA open data with license check","Ephemeris version recorded"],
  "orbit-determination: residuals vs observation uncertainty",
  "Residuals systematic => dynamical model rejected","data_federation"),
 ("astrophysics","Astrophysics","cosmic","Stars, galaxies, transients, gravitational waves",
  ["Selection effects modelled before population claims","Look-elsewhere effect corrected"],
  "population-inference: posterior with selection function",
  "Signal explained by selection effects => claim rejected","simulation_e1"),
]

INSTITUTES = [
    {
        "id": i, "name": n, "target_scale": s, "scope": sc,
        "methodology": m,
        "benchmark_protocol": b,
        "required_reviewers": ["domain reviewer (unaffiliated for E4)",
                                "statistics/methods reviewer",
                                "ethics/safety reviewer where applicable"],
        "acceptance_criteria": [
            "Claim has operational definition + falsification condition",
            "Baseline + negative control defined before run",
            "Evidence record signed, raw results preserved incl. failures",
            "Observation/theory/simulation/prediction/speculation labelled",
        ],
        "falsification_condition": f,
        "execution_capability": cap,
        "evidence_levels_supported": ["E0", "E1"] + (["E2"] if cap == "data_federation" else []),
    }
    for (i, n, s, sc, m, b, f, cap) in _RAW
]

def get_institute(institute_id: str) -> dict:
    for inst in INSTITUTES:
        if inst["id"] == institute_id:
            return inst
    raise KeyError(institute_id)

def validate_institutes(institutes=INSTITUTES) -> dict:
    errors = []
    # Spec says "30 institutes" but enumerates 31 names; all named institutes
    # are implemented and the discrepancy is recorded, none silently dropped.
    if len(institutes) != 31:
        errors.append(f"expected 31 named institutes, got {len(institutes)}")
    ids = [i["id"] for i in institutes]
    if len(set(ids)) != len(ids):
        errors.append("duplicate institute ids")
    for inst in institutes:
        for field in ("methodology", "benchmark_protocol", "required_reviewers",
                      "acceptance_criteria", "falsification_condition",
                      "execution_capability"):
            if not inst.get(field):
                errors.append(f"{inst['id']}: missing {field}")
        if inst["execution_capability"] not in ("simulation_e1", "data_federation", "not_run"):
            errors.append(f"{inst['id']}: bad capability")
    return {"valid": not errors, "count": len(institutes), "errors": errors,
            "by_capability": {c: sum(1 for i in institutes if i["execution_capability"] == c)
                              for c in ("simulation_e1", "data_federation", "not_run")}}
