"""Peer-reviewed benchmark verification tests for Paper III (v3.0.0 remediated solver).

Loads data/peer_benchmarks.json (published reference values with DOIs/URLs) and verifies
the remediated first-principles Paper III solver against Special Metals SMC-045, Sorbom
et al. (2015) ARC, and Riemer & Sayer (1996) ITER VV benchmarks.
"""

import json
import math
from pathlib import Path

import pytest

from src.solver import (
    ARC_VESSEL_GEOMETRY,
    compute_em_disruption_loads,
    compute_sdof_modal_properties,
    compute_shear_key_pin_stresses,
    compute_vessel_shell_stresses,
    run_halo_current_sweep,
    run_time_step_gci_study,
    sdof_transient_half_sine_daf,
)
from src.utils import (
    INCONEL_718_PROPS,
    INCONEL_718_VERIFIED_PROPS,
    evaluate_failure_index,
    evaluate_von_mises,
    solve_strength_reserve_ratio,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "peer_benchmarks.json"
KSI_TO_MPA = 6.894757


@pytest.fixture(scope="module")
def peer():
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


def test_fixture_every_reference_has_citation_and_identifier(peer):
    refs = peer["references"]
    assert len(refs) >= 6
    for key, ref in refs.items():
        assert ref.get("citation"), key
        assert ref.get("doi") or ref.get("url"), key
        assert ref.get("value_source_location"), key


def test_fixture_dois_are_well_formed(peer):
    for key, ref in peer["references"].items():
        doi = ref.get("doi")
        if doi is not None:
            assert doi.startswith("10.") and "/" in doi, (key, doi)


def test_ksi_to_mpa_conversions_match_verified_props(peer):
    smc = peer["references"]["special_metals_smc045_inconel718"]
    rt_min = smc["ams_5662_5663_room_temperature_minimum"]["yield_0p2pct_ksi"] * KSI_TO_MPA
    assert rt_min == pytest.approx(1034.2, abs=0.1)
    assert INCONEL_718_VERIFIED_PROPS["Sy_RT_min_MPa"] == pytest.approx(rt_min, rel=1e-9)
    assert smc["table19_typical_yield_0p2pct_ksi"]["1300F"] * KSI_TO_MPA == pytest.approx(930.8, abs=0.1)
    assert smc["table19_typical_yield_0p2pct_ksi"]["1400F"] * KSI_TO_MPA == pytest.approx(799.8, abs=0.1)
    assert INCONEL_718_VERIFIED_PROPS["Sy_1033K_1400F_typ_MPa"] == pytest.approx(799.8, abs=0.1)


def test_tsai_wu_uniaxial_strengths_recovered():
    """Sanity: comparative 2D Tsai-Wu FI = 1 exactly at each legacy uniaxial strength."""
    p = INCONEL_718_PROPS
    assert evaluate_failure_index(p["X_T"], 0, 0) == pytest.approx(1.0)
    assert evaluate_failure_index(-p["X_C"], 0, 0) == pytest.approx(1.0)
    assert evaluate_failure_index(0, p["Y_T"], 0) == pytest.approx(1.0)
    assert evaluate_failure_index(0, -p["Y_C"], 0) == pytest.approx(1.0)
    assert evaluate_failure_index(0, 0, p["S_13"]) == pytest.approx(1.0)


def test_arc_inconel718_yield_consistent_with_smc045_table19(peer):
    """Sorbom et al. 2015 quote ~940 MPa Inconel 718 yield at 1030 K, citing SMC-045."""
    arc = peer["references"]["sorbom2015_arc"]["inconel_718_yield_stress_at_1030K_MPa_approx"]
    t19 = peer["references"]["special_metals_smc045_inconel718"]["table19_typical_yield_0p2pct_ksi"]
    assert arc == 940 == INCONEL_718_VERIFIED_PROPS["Sy_1030K_ARC_MPa"]
    assert t19["1300F"] * KSI_TO_MPA == pytest.approx(arc, rel=0.02)
    assert t19["1400F"] * KSI_TO_MPA < arc


def test_nominal_1p8_ma_peak_transient_von_mises_below_arc_and_rt_yield(peer):
    """1.8 MA asymmetric halo peak transient von Mises stays below 1030 K (940 MPa) and RT (1034 MPa) yield."""
    df = run_halo_current_sweep(1.8)
    vm_peak = float(df["von_mises_pin_MPa"].max())
    arc_yield = peer["references"]["sorbom2015_arc"]["inconel_718_yield_stress_at_1030K_MPa_approx"]
    rt_yield = peer["references"]["special_metals_smc045_inconel718"]["ams_5662_5663_room_temperature_minimum"]["yield_0p2pct_ksi"] * KSI_TO_MPA
    assert 550.0 < vm_peak < arc_yield < rt_yield


def test_arc_worst_case_3p12_ma_reproduces_sorbom2015_survival_warning(peer):
    """Sorbom et al. 2015 Sec. 5.5.1: f_halo=40% of 7.8 MA (3.12 MA), TPF=2 -> vessel unlikely to survive."""
    arc = peer["references"]["sorbom2015_arc"]
    poloidal_halo = arc["disruption_assumptions"]["f_halo_percent"] / 100.0 * arc["arc_parameters_table7"]["Ip_MA"]
    assert poloidal_halo == pytest.approx(3.12)
    arc_yield = arc["inconel_718_yield_stress_at_1030K_MPa_approx"]

    loads = compute_em_disruption_loads(poloidal_halo)
    pin = compute_shear_key_pin_stresses(loads["F_lat_MN"])
    wall_1cm = compute_vessel_shell_stresses(loads["p_EM_MPa"], t_wall_m=ARC_VESSEL_GEOMETRY["t_inner_m"])
    modal = compute_sdof_modal_properties()
    daf_peak = sdof_transient_half_sine_daf(0.8 * modal["T_n_s"], modal["m_eff_kg"], modal["k_eff_N_m"], zeta=0.05)

    vm_pin_peak = float(evaluate_von_mises(pin["sigma_1_MPa"] * daf_peak, pin["sigma_2_MPa"] * daf_peak, pin["tau_13_MPa"] * daf_peak))
    vm_wall_1cm_peak = float(evaluate_von_mises(wall_1cm["sigma_1_MPa"] * daf_peak, wall_1cm["sigma_2_MPa"] * daf_peak, wall_1cm["tau_13_MPa"] * daf_peak))
    assert vm_pin_peak > arc_yield
    assert vm_wall_1cm_peak > arc_yield


def test_slow_vde_quasi_static_daf_consistent_with_riemer_sayer1996(peer):
    """Riemer & Sayer (1996) ITER slow VDE dynamic/static ratio = 112/107 = 1.047.
    Our SDOF transient ODE reproduces this quasi-static limit for slow pulses (t_d = 50 ms >> T_n)."""
    r = peer["references"]["riemer_sayer1996_iter_vv"]
    iter_ratio = r["symmetric_dynamic_full_VDE_max_stress_MPa"] / r["symmetric_ST28_static_peak_TSC_VDE_max_stress_MPa"]
    assert iter_ratio == pytest.approx(1.0467, abs=1e-3)
    modal = compute_sdof_modal_properties()
    daf_slow_vde = sdof_transient_half_sine_daf(0.050, modal["m_eff_kg"], modal["k_eff_N_m"], zeta=0.05)
    assert abs(daf_slow_vde - iter_ratio) < 0.08


def test_riemer_table_iii_asymmetry_raises_peak_stress(peer):
    t = peer["references"]["riemer_sayer1996_iter_vv"]["table_III_max_vessel_stress_MPa"]
    assert max(t["SH50A_asymmetric_50MN"].values()) == 267
    assert max(t["SH50A_asymmetric_50MN"].values()) > max(t["ST28_symmetric_truss"].values())


def test_remediated_solver_has_no_hardcoded_gci_t00_or_docstring_typo():
    """Verify all previously audited fabrication/docstring defects are permanently resolved."""
    df = run_halo_current_sweep(1.8)
    assert "GCI_percent" not in df.columns
    assert "T00_positivity" not in df.columns
    src = (ROOT / "src" / "solver.py").read_text(encoding="utf-8")
    assert "SRR = 3.0910" not in src
    assert "0.42%" not in src
    assert "T00_positivity" not in src
    # Genuine 3-grid Roache GCI is computed and verified
    modal = compute_sdof_modal_properties()
    gci = run_time_step_gci_study(0.8 * modal["T_n_s"], modal["m_eff_kg"], modal["k_eff_N_m"])
    assert gci["observed_order_p"] == pytest.approx(2.0, abs=0.05)
    assert gci["GCI_12_percent"] < 0.05
