"""Phase 3-4 benchmark tests: measured verdicts, not hardcoded labels.
Each suite is an independent reimplementation; original code never runs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from benchmarks.phase34.suites_math import (run_category_topos, run_koopman,
                                            run_quantum_fisher, run_sheaf,
                                            sheaf_heyting_729)
from benchmarks.phase34.suites_phys import (run_ads_cft, run_axiom,
                                            run_pocket_lab,
                                            run_yang_mills_rg)


def test_sheaf_heyting_729_and_gluing():
    h = sheaf_heyting_729()
    assert h["checks_passed"] == h["checks_total"] == 729
    r = run_sheaf()
    assert r["pass"]
    assert r["gluing"]["consistent_glued"] == r["gluing"]["trials"]
    assert r["gluing"]["inconsistent_rejected"] == r["gluing"]["trials"]


def test_category_topos():
    r = run_category_topos()
    assert r["pass"] and r["pullback_ok"] == 27
    assert r["excluded_middle_failures"] == [0.5]
    assert r["double_negation_failures"] == [0.5]


def test_koopman_edmd_beats_baselines_held_out():
    r = run_koopman(range(5))
    agg = r["aggregate"]
    assert r["pass"]
    assert agg["edmd_noisy_train_rmse"]["mean"] < 0.05
    assert agg["edmd_rmse"]["mean"] < 0.2 * agg["dmd_rmse"]["mean"]
    assert agg["dmd_rmse"]["mean"] < agg["persistence_rmse"]["mean"]
    eig = r["edmd_eig_magnitudes_mean_top4"]
    for got, want in zip(eig, [1.0, 0.9, 0.81, 0.8]):
        assert abs(got - want) < 1e-6


def test_quantum_fisher_formula_and_gain_artifact():
    r = run_quantum_fisher()
    assert r["pass"] and r["max_abs_error_analytic_vs_bures"] < 5e-3
    assert r["gain_ratio_vs_floor"]["gamma_floor_0.01"] == 10000.0
    assert r["gain_ratio_vs_floor"]["gamma_floor_0"] == "inf (diverges)"


def test_axiom_false_alarm_on_benign_correlated():
    r = run_axiom(range(5), trials_per_seed=40)
    agg = r["aggregate_alarm_rate"]
    assert agg["isotropic"]["mean"] < 0.05
    assert agg["planted_signal"]["mean"] > 0.9
    assert agg["ar1_correlated"]["mean"] > 0.9  # benign but alarms
    assert not r["no_false_alarm_claim_holds"]


def test_yang_mills_rg_is_linear_lowpass():
    r = run_yang_mills_rg(range(5))
    assert r["linearity_max_error"] < 1e-9
    assert r["high_k_energy_frac_after_rg"] < r["high_k_energy_frac_before"]
    assert not r["beyond_lowpass_claim_holds"]


def test_ads_cft_haar_vs_dct_baseline():
    r = run_ads_cft(range(5))
    sweep = r["keep_frac_sweep_energy"]
    for frac in ("0.01", "0.05", "0.2"):
        assert sweep[frac]["haar_mera_like"]["mean"] < sweep[frac]["dct"]["mean"]
    assert not r["beats_classical_baseline"]


def test_pocket_lab_vectors_and_tamper():
    r = run_pocket_lab(range(2))
    assert r["pass"] and r["original_code_executed"] is False
    assert r["bit_flips_rejected"] == r["bit_flips_tested"] == 160
