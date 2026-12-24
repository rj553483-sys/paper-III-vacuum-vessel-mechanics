"""Unit tests for Paper III first-principles EM disruption, thin-shell, SDOF ODE, Roache GCI, and failure criteria."""

import json
import math
from pathlib import Path

import pytest

from src.solver import (
    ARC_VESSEL_GEOMETRY,
    build_benchmark_summary,
    compute_em_disruption_loads,
    compute_sdof_modal_properties,
    compute_shear_key_pin_stresses,
    compute_vessel_shell_stresses,
    run_halo_current_sweep,
    run_time_step_gci_study,
    sdof_harmonic_daf,
    sdof_transient_exponential_daf,
    sdof_transient_half_sine_daf,
)
from src.utils import (
    INCONEL_718_PROPS,
    INCONEL_718_VERIFIED_PROPS,
    compute_asme_sm_allowable,
    evaluate_failure_index,
    evaluate_isotropic_margins,
    evaluate_tresca_stress_intensity,
    evaluate_von_mises,
    solve_strength_reserve_ratio,
)

ROOT = Path(__file__).resolve().parents[1]


def test_em_loads_scale_linearly_with_halo_current():
    l1 = compute_em_disruption_loads(1.8)
    l2 = compute_em_disruption_loads(3.6)
    assert l1["p_EM_MPa"] == pytest.approx(2.0 * 1.8e6 * 9.2 / (2.0 * math.pi * 3.30) / 1e6, rel=1e-9)
    assert l1["F_lat_MN"] == pytest.approx(0.5 * (2.0 - 1.0) * 1.8e6 * 9.2 * (2.0 * 1.13) / 1e6, rel=1e-9)
    assert l2["p_EM_MPa"] == pytest.approx(2.0 * l1["p_EM_MPa"], rel=1e-12)
    assert l2["F_lat_MN"] == pytest.approx(2.0 * l1["F_lat_MN"], rel=1e-12)


def test_thin_shell_and_pin_stresses_are_physics_derived():
    loads = compute_em_disruption_loads(1.8)
    wall = compute_vessel_shell_stresses(loads["p_EM_MPa"])
    pin = compute_shear_key_pin_stresses(loads["F_lat_MN"])
    # Timoshenko clamped shell: |sigma_theta_m| = p*a/t, |sigma_phi_m| = 0.5*|sigma_theta_m|
    assert wall["sigma_phi_membrane_MPa"] == pytest.approx(0.5 * wall["sigma_theta_membrane_MPa"], rel=1e-12)
    assert wall["sigma_1_MPa"] < wall["sigma_phi_membrane_MPa"] < 0.0
    # Jourawski circular-section shear: tau_13 = (4/3) * F_pin / A_pin
    expected_tau = (4.0 / 3.0) * (pin["F_pin_peak_MN"] / pin["A_pin_m2"])
    assert pin["tau_13_MPa"] == pytest.approx(expected_tau, rel=1e-12)


def test_sdof_harmonic_and_transient_daf_physics():
    modal = compute_sdof_modal_properties()
    f_n = modal["f_n_Hz"]
    assert 50.0 < f_n < 250.0
    # Harmonic DAF: exact static limit (f -> 0 => DAF -> 1) and resonant peak (~1/(2*zeta))
    assert sdof_harmonic_daf(1e-6, f_n, zeta=0.05) == pytest.approx(1.0, rel=1e-6)
    assert sdof_harmonic_daf(f_n, f_n, zeta=0.05) == pytest.approx(1.0 / (2.0 * 0.05), rel=1e-6)
    # Transient half-sine DAF: slow quasi-static pulse (t_d = 20*T_n) approaches 1.0
    daf_slow = sdof_transient_half_sine_daf(20.0 * modal["T_n_s"], modal["m_eff_kg"], modal["k_eff_N_m"], zeta=0.05)
    assert daf_slow == pytest.approx(1.0, abs=0.03)
    # Matched resonant transient pulse exceeds static (1.4 < DAF < 1.8 for zeta=0.05)
    daf_res = sdof_transient_half_sine_daf(0.8 * modal["T_n_s"], modal["m_eff_kg"], modal["k_eff_N_m"], zeta=0.05)
    assert 1.55 < daf_res < 1.75
    # Exponential quench pulse also exceeds static
    daf_exp = sdof_transient_exponential_daf(0.4 * modal["T_n_s"], modal["m_eff_kg"], modal["k_eff_N_m"], zeta=0.05)
    assert 1.55 < daf_exp < 1.85


def test_true_three_grid_roache_gci_second_order_convergence():
    modal = compute_sdof_modal_properties()
    gci = run_time_step_gci_study(0.8 * modal["T_n_s"], modal["m_eff_kg"], modal["k_eff_N_m"], zeta=0.05, n_coarse=200)
    assert gci["observed_order_p"] == pytest.approx(2.0, abs=0.05)
    assert gci["asymptotic_range_ratio"] == pytest.approx(1.0, abs=0.02)
    assert 0.0 < gci["GCI_12_percent"] < 0.05
    assert gci["daf_values"]["richardson_extrapolated"] == pytest.approx(gci["daf_values"]["solve_ivp_ref"], rel=1e-5)


def test_isotropic_von_mises_tresca_and_asme_sm_invariants():
    # Pure uniaxial tension sigma_1 = 500 MPa -> vM = Tresca = 500 MPa
    assert evaluate_von_mises(500.0, 0.0, 0.0) == pytest.approx(500.0)
    assert evaluate_tresca_stress_intensity(500.0, 0.0, 0.0) == pytest.approx(500.0)
    # Pure shear tau_13 = 100 MPa -> vM = sqrt(3)*100, Tresca = 200 MPa
    assert evaluate_von_mises(0.0, 0.0, 100.0) == pytest.approx(math.sqrt(3.0) * 100.0)
    assert evaluate_tresca_stress_intensity(0.0, 0.0, 100.0) == pytest.approx(200.0)
    # ASME S_m = min(2/3 Sy, 1/3 Su)
    assert compute_asme_sm_allowable(1034.2, 1241.1) == pytest.approx(1241.1 / 3.0)
    assert compute_asme_sm_allowable(940.0) == pytest.approx(940.0 * 2.0 / 3.0)
    margins = evaluate_isotropic_margins(-270.13, -185.64, 180.09, 940.0)
    assert margins["tresca_intensity_MPa"] >= margins["von_mises_MPa"]


def test_sweep_and_benchmark_json_reconcile_without_hardcoded_labels():
    df = run_halo_current_sweep(1.8)
    assert len(df) == 31
    assert "GCI_percent" not in df.columns
    assert "T00_positivity" not in df.columns
    with open(ROOT / "data" / "benchmark_summary.json", encoding="utf-8") as f:
        summary = json.load(f)
    peak = df.loc[df["DAF_transient"].idxmax()]
    nom = summary["nominal_1p8_MA_case"]
    assert float(peak["DAF_transient"]) == pytest.approx(nom["DAF_transient_half_sine_peak"], abs=1e-4)
    assert float(peak["von_mises_pin_MPa"]) == pytest.approx(nom["pin_peak_transient_stress_MPa"]["von_mises"], abs=0.05)


def test_plane_stress_tsai_wu_proportional_srr_exact():
    s1, s2, t13 = -270.13, -185.64, 180.09
    srr = solve_strength_reserve_ratio(s1, s2, t13)
    assert evaluate_failure_index(s1 * srr, s2 * srr, t13 * srr) == pytest.approx(1.0, abs=1e-10)
