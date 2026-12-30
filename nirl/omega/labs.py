"""NIRL Omega5: scientific simulation labs (E1 simulations, labelled as such).

Every experiment is a SIMULATION with analytic/theoretical baseline and a
falsification check. A simulation is not an observation of physical reality.
Labs needing hardware/wet-lab/telescope access are NOT_RUN, never simulated
into existence. Formal verification: Lean/Z3 absent on this VM -> NOT_RUN.
"""
from __future__ import annotations

import math

import numpy as np

META = {"observation_type": "simulation", "evidence_level": "E1"}


def _rec(lab, name, result, baseline, falsification, passed, limitations):
    return {"lab": lab, "experiment": name, **META, "result": result,
            "baseline": baseline, "falsification_condition": falsification,
            "status": "PASS" if passed else "FAIL", "limitations": limitations}


def quantum_chsh(seed=0, n=200_000):
    """CHSH for singlet state, sampled from quantum probabilities."""
    rng = np.random.default_rng(seed)
    # E(a,b) = -cos(a-b); angles for maximal violation
    a, ap, b, bp = 0.0, math.pi / 2, math.pi / 4, -math.pi / 4
    def corr(x, y):
        p_same = (1 - math.cos(x - y)) / 2  # P(A=B) for singlet
        same = rng.random(n) < p_same
        return float(np.mean(np.where(same, 1.0, -1.0)))
    S = corr(a, b) + corr(a, bp) + corr(ap, b) - corr(ap, bp)
    return _rec("quantum-research-lab", "chsh-singlet-simulation",
                {"S": S, "abs_S": abs(S), "n_per_setting": n},
                "classical bound |S|<=2; Tsirelson 2.828",
                "|S|>2.828+3sigma => implementation bug; |S|<=2 => no violation",
                2.0 < abs(S) <= 2.828 + 0.02,
                ["simulation of QM probabilities, not a Bell experiment"])


def physical_orbit(seed=0):
    """Kepler orbit RK4: conservation of energy/angular momentum."""
    mu, r0, v0, dt, steps = 1.0, np.array([1.0, 0.0]), np.array([0.0, 0.8]), 0.001, 20000
    def acc(r): return -mu * r / np.linalg.norm(r) ** 3
    r, v = r0.copy(), v0.copy()
    E0 = 0.5 * v @ v - mu / np.linalg.norm(r); L0 = r[0] * v[1] - r[1] * v[0]
    for _ in range(steps):
        def f(r_, v_): return v_, acc(r_)
        k1r, k1v = f(r, v); k2r, k2v = f(r + dt/2*k1r, v + dt/2*k1v)
        k3r, k3v = f(r + dt/2*k2r, v + dt/2*k2v); k4r, k4v = f(r + dt*k3r, v + dt*k3v)
        r = r + dt/6*(k1r + 2*k2r + 2*k3r + k4r); v = v + dt/6*(k1v + 2*k2v + 2*k3v + k4v)
    E1 = 0.5 * v @ v - mu / np.linalg.norm(r); L1 = r[0] * v[1] - r[1] * v[0]
    drift = max(abs(E1 - E0), abs(L1 - L0))
    return _rec("physical-simulation-engine", "kepler-orbit-rk4",
                {"energy_drift": abs(E1 - E0), "angular_momentum_drift": abs(L1 - L0),
                 "periods_approx": steps * dt / (2 * math.pi)},
                "analytic conservation E,L constant",
                "drift>1e-6 => numerical result invalid", drift < 1e-6,
                ["Newtonian point mass; no GR, no perturbations"])


def photonic_interference(seed=0):
    lam, d, L = 532e-9, 0.1e-3, 1.0
    x = np.linspace(-0.02, 0.02, 4001)
    I = np.cos(np.pi * d * x / (lam * L)) ** 2
    fringe = lam * L / d
    # measured fringe spacing from peaks
    peaks = x[1:-1][(I[1:-1] > I[:-2]) & (I[1:-1] > I[2:]) & (I[1:-1] > 0.99)]
    spacing = float(np.median(np.diff(peaks))) if len(peaks) > 2 else None
    return _rec("photonic-computing-lab", "double-slit-fringe-spacing",
                {"fringe_spacing_m": spacing, "theory_m": fringe},
                "theory lambda*L/d", "spacing deviates >1% from theory",
                spacing is not None and abs(spacing - fringe) / fringe < 0.01,
                ["ideal coherent monochromatic simulation; no detector noise"])


def materials_ising(seed=0):
    """2D Ising Metropolis: magnetisation drops across Tc=2.269 (J=kB=1)."""
    rng = np.random.default_rng(seed)
    def run(T, N=24, sweeps=300):
        s = rng.choice([-1, 1], size=(N, N))
        for _ in range(sweeps):
            for _ in range(N * N):
                i, j = rng.integers(N), rng.integers(N)
                nb = s[(i+1) % N, j] + s[(i-1) % N, j] + s[i, (j+1) % N] + s[i, (j-1) % N]
                dE = 2 * s[i, j] * nb
                if dE <= 0 or rng.random() < math.exp(-dE / T):
                    s[i, j] *= -1
        return abs(float(s.mean()))
    m_low, m_high = run(1.5), run(3.5)
    return _rec("material-discovery-engine", "ising-2d-phase-transition",
                {"abs_magnetisation_T1.5": m_low, "abs_magnetisation_T3.5": m_high},
                "Onsager Tc=2.269: ordered below, disordered above",
                "m(T<Tc) not >> m(T>Tc) => simulation/claim rejected",
                m_low > 0.7 and m_high < 0.35,
                ["finite 24x24 lattice; critical exponents not estimated"])


def molecular_lj(seed=0):
    """Lennard-Jones dimer: minimum at 2^(1/6) sigma, depth epsilon."""
    r = np.linspace(0.8, 3.0, 20001)
    U = 4 * (r ** -12 - r ** -6)
    i = int(np.argmin(U))
    return _rec("molecular-simulation-lab", "lennard-jones-minimum",
                {"r_min": float(r[i]), "U_min": float(U[i])},
                "analytic r_min=2^(1/6)=1.12246, U_min=-1",
                "deviation >1e-3 => implementation rejected",
                abs(r[i] - 2 ** (1/6)) < 1e-3 and abs(U[i] + 1) < 1e-3,
                ["pair potential only; no many-body/quantum effects"])


def biological_logistic(seed=0):
    r_, K, y, dt = 0.5, 100.0, 1.0, 0.01
    for _ in range(20000):
        y += dt * r_ * y * (1 - y / K)
    return _rec("biological-systems-lab", "logistic-growth-carrying-capacity",
                {"final_population": y}, "analytic equilibrium K=100",
                "final population deviates from K by >1%",
                abs(y - K) / K < 0.01,
                ["deterministic toy model; no stochasticity, no real organism"])


def neuroscience_lif(seed=0):
    """Leaky integrate-and-fire rate vs analytic curve."""
    tau, Vth, Vreset = 0.02, 1.0, 0.0
    def rate(I):
        if I <= Vth: return 0.0
        return 1.0 / (tau * math.log((I - Vreset) / (I - Vth)))
    # numeric
    def rate_num(I, T=5.0, dt=1e-5):
        V, spikes = Vreset, 0
        for _ in range(int(T / dt)):
            V += dt * (-V + I) / tau
            if V >= Vth: spikes += 1; V = Vreset
        return spikes / T
    I = 1.5
    ra, rn = rate(I), rate_num(I)
    return _rec("neuroscience-intelligence-lab", "lif-firing-rate",
                {"analytic_hz": ra, "numeric_hz": rn},
                "analytic LIF rate formula", "numeric deviates >2% from analytic",
                abs(rn - ra) / ra < 0.02,
                ["single point neuron simulation; no cognition claim"])


def agi_agent_gridworld(seed=0):
    """Tabular Q-learning gridworld vs random baseline. Not an AGI claim."""
    rng = np.random.default_rng(seed)
    N, goal = 6, (5, 5)
    Q = np.zeros((N, N, 4))
    moves = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    def step(s, a):
        ns = (min(max(s[0] + moves[a][0], 0), N-1), min(max(s[1] + moves[a][1], 0), N-1))
        return ns, (1.0 if ns == goal else -0.01), ns == goal
    for ep in range(3000):
        s, eps = (0, 0), max(0.05, 1 - ep / 2000)
        for _ in range(100):
            a = int(rng.integers(4)) if rng.random() < eps else int(np.argmax(Q[s]))
            ns, rew, done = step(s, a)
            Q[s][a] += 0.1 * (rew + 0.95 * Q[ns].max() - Q[s][a])
            s = ns
            if done: break
    def evaluate(policy):
        wins = 0
        for _ in range(200):
            s = (0, 0)
            for _ in range(50):
                s, _, done = step(s, policy(s))
                if done: wins += 1; break
        return wins / 200
    learned = evaluate(lambda s: int(np.argmax(Q[s])))
    random = evaluate(lambda s: int(rng.integers(4)))
    return _rec("agi-research-observatory", "gridworld-qlearning-vs-random",
                {"learned_success": learned, "random_success": random},
                "random policy baseline; optimal path length 10",
                "learned not > random => learning claim rejected",
                learned > 0.9 and learned > random,
                ["toy gridworld; establishes nothing about AGI"])


def robotics_control(seed=0):
    """PD control of double integrator vs analytic settling."""
    dt, x, v, kp, kd = 0.001, 1.0, 0.0, 25.0, 10.0  # critically damped wn=5
    peak_overshoot, t_settle = 0.0, None
    for k in range(5000):
        a = -kp * x - kd * v
        v += dt * a; x += dt * v
        peak_overshoot = max(peak_overshoot, -x)
        if t_settle is None and abs(x) < 0.02 and k * dt > 0.1:
            t_settle = k * dt
    return _rec("robotics-simulation-lab", "pd-control-critical-damping",
                {"overshoot": peak_overshoot, "settling_time_s": t_settle},
                "analytic critically damped: zero overshoot, ~4/(zeta*wn)=0.8s",
                "overshoot>1% or no settling => control claim rejected",
                peak_overshoot < 0.01 and t_settle is not None and t_settle < 1.5,
                ["linear double-integrator simulation; no hardware"])


def planetary_kepler(seed=0):
    """Kepler third law check across synthetic planets (simulation)."""
    a = np.array([0.39, 0.72, 1.0, 1.52, 5.2, 9.5])  # AU, approx real values as inputs
    T = a ** 1.5
    ratio = T ** 2 / a ** 3
    return _rec("planetary-systems-lab", "kepler-third-law-consistency",
                {"T2_over_a3": ratio.tolist(), "max_deviation": float(np.max(np.abs(ratio - 1)))},
                "T^2 = a^3 in AU/year units (solar mass)",
                "deviation >1e-9 in simulation arithmetic",
                float(np.max(np.abs(ratio - 1))) < 1e-9,
                ["arithmetic consistency of inputs; not new observation"])


def astrophysics_hubble(seed=0):
    """Linear Hubble fit on SYNTHETIC data with known H0 (method validation)."""
    rng = np.random.default_rng(seed)
    H0_true, d = 70.0, rng.uniform(10, 200, 200)  # Mpc
    v = H0_true * d + rng.normal(0, 150, 200)
    H0_fit = float(np.sum(d * v) / np.sum(d * d))
    resid = v - H0_fit * d
    se = float(np.sqrt(np.sum(resid ** 2) / (len(d) - 1) / np.sum(d ** 2)))
    return _rec("astrophysics-observatory", "hubble-fit-method-validation",
                {"H0_true": H0_true, "H0_fit": H0_fit, "se": se},
                "known synthetic H0=70 km/s/Mpc",
                "true H0 outside fit +-3se => method rejected",
                abs(H0_fit - H0_true) < 3 * se,
                ["SYNTHETIC data: validates fitting method only, measures no real H0"])


def cosmology_friedmann(seed=0):
    """Flat LambdaCDM age integral vs known approx 13.8 Gyr (H0=67.4, Om=0.315)."""
    Om, H0 = 0.315, 67.4  # km/s/Mpc
    a = np.linspace(1e-6, 1.0, 200000)
    integrand = 1.0 / np.sqrt(Om / a + (1 - Om) * a ** 2)
    trapezoid = getattr(np, 'trapezoid', None) or np.trapz  # numpy>=2 renamed trapz
    age_hubble_units = float(trapezoid(integrand, a))
    hubble_time_gyr = 977.8 / H0
    age = age_hubble_units * hubble_time_gyr
    return _rec("cosmology-research-engine", "lcdm-age-integral",
                {"age_gyr": age, "hubble_time_gyr": hubble_time_gyr},
                "published LCDM age ~13.8 Gyr for these parameters",
                "age outside 13.5-14.1 Gyr => integration/params rejected",
                13.5 < age < 14.1,
                ["parameter-dependent simulation; not a measurement of the universe"])


def math_discovery(seed=0):
    """Conjecture check: Goldbach finite verification, labelled NOT a proof."""
    N = 20000
    sieve = np.ones(N + 1, dtype=bool); sieve[:2] = False
    for i in range(2, int(N ** 0.5) + 1):
        if sieve[i]: sieve[i*i::i] = False
    primes = np.flatnonzero(sieve)
    prime_set = set(primes.tolist())
    counterexamples = [n for n in range(4, N + 1, 2)
                       if not any((n - p) in prime_set for p in primes if p < n)]
    return _rec("mathematical-discovery-lab", "goldbach-finite-check",
                {"checked_even_up_to": N, "counterexamples": counterexamples[:5],
                 "epistemic": "numerical evidence, NOT a proof"},
                "conjecture: every even n>2 is sum of two primes",
                "one counterexample refutes; none found proves nothing",
                len(counterexamples) == 0,
                ["finite check only; formal proof absent (Lean/Z3 NOT_RUN)"])


LAB_EXPERIMENTS = [quantum_chsh, physical_orbit, photonic_interference,
                   materials_ising, molecular_lj, biological_logistic,
                   neuroscience_lif, agi_agent_gridworld, robotics_control,
                   planetary_kepler, astrophysics_hubble, cosmology_friedmann,
                   math_discovery]

NOT_RUN_LABS = {
    "formal-verification-network": "Lean 4 and Z3 not installed on this VM; no formal proof claimed",
    "autonomous-agent-lab-live": "no live external agent environment authorized; gridworld sim only",
    "wet-lab-biotechnology": "no wet lab, biosafety gate closed",
    "telescope-observatory": "no telescope; federation data only",
    "particle-collider": "no collider; CERN open data only",
    "photonic-hardware": "no photonic hardware; wave-optics simulation only",
    "semiconductor-fab": "no fab access",
    "human-subject-studies": "no ethics approval record; not run",
}


class UnknownPhenomenaRegistry:
    """Anomalies with falsification conditions; speculation labelled."""
    def __init__(self):
        self.entries = []

    def register(self, name, description, falsification_condition, epistemic="speculation"):
        if not falsification_condition:
            raise ValueError("unknown phenomena still need falsification conditions")
        if epistemic not in ("observation", "theory", "simulation", "prediction", "speculation"):
            raise ValueError("bad epistemic label")
        e = {"name": name, "description": description,
             "falsification_condition": falsification_condition,
             "epistemic": epistemic, "status": "UNRESOLVED"}
        self.entries.append(e)
        return e
