"""Peer-reviewed benchmark fixture checks for Paper III (vacuum-vessel shear-key Tsai-Wu screening).

Loads data/peer_benchmarks.json (published reference values with DOIs/URLs) and compares the
Paper III solver inputs/outputs against them.

Design rule: these tests assert ground truth, including documented discrepancies.
A test that records a discrepancy asserts that the discrepancy still exists as audited; it is
NOT a claim that the solver agrees with the published result.
"""

import json
import math
from pathlib import Path

import pytest

from src.utils import INCONEL_718_PROPS, evaluate_failure_index, solve_strength_reserve_ratio
from src.solver import run_halo_current_sweep

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "peer_benchmarks.json"
KSI_TO_MPA = 6.894757


@pytest.fixture(scope="module")
def peer():
    with open(FIXTURE) as f:
        return json.load(f)


def von_mises_plane_stress(s1, s2, t13):
    return math.sqrt(s1 * s1 - s1 * s2 + s2 * s2 + 3.0 * t13 * t13)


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


def test_ksi_to_mpa_conversions_in_fixture(peer):
    smc = peer["references"]["special_metals_smc045_inconel718"]
    assert smc["ams_5662_5663_room_temperature_minimum"]["yield_0p2pct_ksi"] * KSI_TO_MPA == pytest.approx(1034.2, abs=0.1)
    assert smc["table19_typical_yield_0p2pct_ksi"]["1300F"] * KSI_TO_MPA == pytest.approx(930.8, abs=0.1)
    assert smc["table19_typical_yield_0p2pct_ksi"]["1400F"] * KSI_TO_MPA == pytest.approx(799.8, abs=0.1)


def test_tsai_wu_uniaxial_strengths_recovered(peer):
    """Sanity: FI = 1 exactly at each uniaxial strength used by the solver."""
    p = INCONEL_718_PROPS
    assert evaluate_failure_index(p["X_T"], 0, 0) == pytest.approx(1.0)
    assert evaluate_failure_index(-p["X_C"], 0, 0) == pytest.approx(1.0)
    assert evaluate_failure_index(0, p["Y_T"], 0) == pytest.approx(1.0)
    assert evaluate_failure_index(0, -p["Y_C"], 0) == pytest.approx(1.0)
    assert evaluate_failure_index(0, 0, p["S_13"]) == pytest.approx(1.0)


def test_repo_inconel718_tensile_strengths_below_published_rt_minimum_yield(peer):
    """DISCREPANCY (documented): repo X_T=965 and Y_T=860 MPa are below the AMS 5662/5663
    room-temperature minimum 0.2% yield of 150 ksi (1034 MPa) in Special Metals SMC-045.
    No source for the repo's anisotropic strengths is cited in the repository."""
    smc = peer["references"]["special_metals_smc045_inconel718"]
    assert peer["repository_values_under_audit"]["inconel_718_tsai_wu_strengths_MPa"]["X_T"] == INCONEL_718_PROPS["X_T"]
    rt_yield = smc["ams_5662_5663_room_temperature_minimum"]["yield_0p2pct_ksi"] * KSI_TO_MPA
    assert INCONEL_718_PROPS["X_T"] < rt_yield
    assert INCONEL_718_PROPS["Y_T"] < rt_yield
    assert peer["repository_values_under_audit"]["strengths_source_cited_in_repo"] is None


def test_arc_inconel718_yield_consistent_with_smc045_table19(peer):
    """Sorbom et al. 2015 quote ~940 MPa Inconel 718 yield at 1030 K, citing SMC-045.
    SMC-045 Table 19 typical yield is 135 ksi (931 MPa) at 1300 F (978 K) and 116 ksi (800 MPa) at 1400 F (1033 K)."""
    arc = peer["references"]["sorbom2015_arc"]["inconel_718_yield_stress_at_1030K_MPa_approx"]
    t19 = peer["references"]["special_metals_smc045_inconel718"]["table19_typical_yield_0p2pct_ksi"]
    assert arc == 940
    assert t19["1300F"] * KSI_TO_MPA == pytest.approx(arc, rel=0.02)
    assert t19["1400F"] * KSI_TO_MPA < arc


def test_resonant_von_mises_below_arc_and_rt_yield(peer):
    """Informational cross-check with an isotropic von Mises equivalent of the repo's resonant stress state."""
    vm_res = von_mises_plane_stress(-158.5 * 1.85, -110.0 * 1.85, 180.0 * 1.85)
    arc_yield = peer["references"]["sorbom2015_arc"]["inconel_718_yield_stress_at_1030K_MPa_approx"]
    rt_yield = peer["references"]["special_metals_smc045_inconel718"]["ams_5662_5663_room_temperature_minimum"]["yield_0p2pct_ksi"] * KSI_TO_MPA
    assert vm_res == pytest.approx(632.76, abs=0.05)
    assert vm_res < arc_yield < rt_yield
    # von Mises utilisation (~0.67 of ARC yield) is far higher than the Tsai-Wu FI (0.3674)
    assert vm_res / arc_yield > evaluate_failure_index(-158.5 * 1.85, -110.0 * 1.85, 180.0 * 1.85)


def test_halo_current_below_arc_worst_case_poloidal_halo(peer):
    """Repo uses 1.8 MA halo current. ARC worst-case assumption: f_halo = 40% of Ip = 7.8 MA -> 3.12 MA poloidal halo (before TPF=2)."""
    arc = peer["references"]["sorbom2015_arc"]
    poloidal_halo = arc["disruption_assumptions"]["f_halo_percent"] / 100.0 * arc["arc_parameters_table7"]["Ip_MA"]
    assert poloidal_halo == pytest.approx(3.12)
    assert peer["repository_values_under_audit"]["halo_current_peak_MA"] < poloidal_halo


def test_repo_daf_exceeds_iter_vv_dynamic_to_static_ratio(peer):
    """DISCREPANCY (documented): repo resonant DAF = 1.85 vs Riemer & Sayer 1996 ITER VV:
    dynamic full-VDE 112 MPa vs static 107 MPa (ratio ~1.047). Different structure/loading, so this is a
    flag for justification, not a direct refutation."""
    r = peer["references"]["riemer_sayer1996_iter_vv"]
    ratio = r["symmetric_dynamic_full_VDE_max_stress_MPa"] / r["symmetric_ST28_static_peak_TSC_VDE_max_stress_MPa"]
    assert ratio == pytest.approx(1.0467, abs=1e-3)
    assert peer["repository_values_under_audit"]["resonant_DAF"] > 1.5 * ratio


def test_riemer_table_iii_asymmetry_raises_peak_stress(peer):
    t = peer["references"]["riemer_sayer1996_iter_vv"]["table_III_max_vessel_stress_MPa"]
    assert max(t["SH50A_asymmetric_50MN"].values()) == 267
    assert max(t["SH50A_asymmetric_50MN"].values()) > max(t["ST28_symmetric_truss"].values())


def test_gci_and_t00_columns_are_hardcoded_constants(peer):
    """DISCREPANCY (documented): GCI_percent=0.42 and T00_positivity='PASSED' are constant labels;
    the closed-form solver has no spatial grid, so no Roache GCI is computed."""
    df = run_halo_current_sweep()
    assert set(df["GCI_percent"].unique()) == {0.42}
    assert set(df["T00_positivity"].unique()) == {"PASSED"}


def test_solver_docstring_static_srr_typo_documented():
    """DISCREPANCY (documented): src/solver.py docstring says static SRR = 3.0910; computed value is 2.9543."""
    src = (ROOT / "src" / "solver.py").read_text()
    computed = float(solve_strength_reserve_ratio(-158.5, -110.0, 180.0))
    assert computed == pytest.approx(2.9543, abs=1e-4)
    assert "SRR = 3.0910" in src
