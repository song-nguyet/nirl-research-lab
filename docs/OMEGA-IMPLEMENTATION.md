# NIRL Ω — Cosmic-Scale Universal Research Infrastructure

Version 4.0.0-omega. Expansion of NIRL v3.1; existing functionality and
evidence preserved (ledger append-only: 30 → 51 records, verify valid).
Original Neuralese repositories remain read-only.

This is research infrastructure, not a claim that NIRL has solved
fundamental scientific problems. Observation / theory / simulation /
prediction / speculation are separated in every record. A simulation is
not an observation of physical reality. E4 requires an unaffiliated party;
the AI proposer can never certify its own conclusion (enforced in code).

## Implemented (Ω1–Ω8)

- **Ω1 Registry** (`nirl/omega/systems.py`): universal research registry,
  22 targets seeded (16 Neuralese repos + protocol/theory/datasets),
  provenance mandatory, unique IDs.
- **Ω2 Data federation** (`nirl/omega/federation.py`): connectors NOAA,
  CERN Open Data, UniProt (EBI), Crossref, NASA, ESA, Materials Project —
  each with source ID, license, access policy, rate-limit handling,
  payload SHA-256. Real small queries run 2026-12-30: NOAA PASS
  (grid LWX/Washington), CERN PASS (82,446 records), UniProt PASS
  (P01308 Insulin), Crossref PASS; NASA NOT_RUN (HTTP 503 on DEMO_KEY),
  ESA NOT_RUN (no keyless API verified), Materials Project NOT_RUN
  (personal API key required, none held). No data fabricated.
- **Ω3 Institutes** (`nirl/omega/institutes.py`): the spec says 30
  institutes but enumerates 31 names; all 31 implemented, discrepancy
  recorded. Each: methodology, benchmark protocol, required reviewers,
  acceptance criteria, falsification condition, honest execution
  capability (20 simulation_e1 / 8 data_federation / 3 not_run:
  biotechnology wet-lab, cognitive human-subject, semiconductor fab).
- **Ω4 Knowledge graph + hypothesis engine**
  (`nirl/omega/knowledge_graph.py`): typed nodes/edges with provenance,
  competing theories coexist (LambdaCDM vs modified gravity), H0-tension
  contradiction preserved, `causes` edges refused without research
  design, 10-step discovery pipeline, certification gates.
- **Ω5 Simulation labs** (`nirl/omega/labs.py`): 13 E1 experiments with
  analytic baselines + falsification checks, all PASS, all labelled
  simulation: CHSH |S|=2.825 (classical bound 2, Tsirelson 2.828),
  Kepler orbit drift ~1e-13, double-slit fringe exact, Ising
  m=0.997@T1.5 vs 0.042@T3.5, Lennard-Jones minimum exact, logistic
  K reached, LIF rate 45.4 vs 45.51 Hz analytic, gridworld Q-learning
  1.0 vs random 0.15, PD control zero overshoot, Kepler III exact,
  Hubble fit on synthetic data 69.86±0.086 (true 70; method validation
  only), LCDM age integral 13.80 Gyr, Goldbach finite check to 20,000
  (numerical evidence, NOT a proof). Unknown Phenomena Registry included.
- **Ω6 Compute** (`compute_adapters`): CPU local PASS (real profile);
  GPU/NPU/FPGA/photonic/mobile/cloud/Docker/Lean/cargo NOT_RUN —
  absent on this VM, no capability claimed.
- **Ω7 Governance**: ethics/human-subject/privacy/licensing/biosafety/
  dual-use/COI/publication gates enforced by `governance_check`;
  human-subject and wet-lab work blocked by default.
- **Ω8 Portal**: `docs/omega-portal.html` rendered from real current
  data (institutes, federation, labs, compute, ledger count).

Evidence metadata extended: domain, target scale, observation type,
dataset origin, model assumptions, uncertainty, reproducibility,
independent review, falsification condition, limitations — validated
before every ledger append.

## Not done / NOT_RUN (transparent)

- Formal verification network: Lean 4 / Z3 absent → NOT_RUN, no proof claimed.
- Wet lab, telescope, collider, photonic hardware, semiconductor fab,
  human-subject studies: NOT_RUN (no facilities / ethics gate).
- NASA/ESA/Materials Project data: NOT_RUN as above.
- GPU/NPU/FPGA/cloud/Android-device execution: NOT_RUN.
- E4 independent reproduction: not achieved; requires unaffiliated party.
- External checkpoint anchoring remains interface-level (v3.1), not
  independently anchored.

## Run

```sh
python3 -m nirl.omega.run_omega   # federation + labs -> signed evidence
python3 -m pytest tests/test_omega.py -q
```
