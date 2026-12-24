"""Structural mechanics material properties and failure criteria for Paper III.

Provides:
1. Literature-verified Inconel 718 (UNS N07718) mechanical properties from
   Special Metals Corporation Pub. No. SMC-045 (AMS 5662/5663 minimums and
   Table 19 elevated-temperature typicals) and Sorbom et al. (2015, Fusion
   Eng. Des. 100, 378-405, Sec. 5.5.1, ~940 MPa yield at 1030 K).
2. Isotropic ductile qualification criteria (von Mises equivalent stress,
   Tresca / ASME BPVC Section III stress intensity, yield factors of safety,
   and ASME Section III primary membrane S_m and Level D faulted margins).
3. 2D plane-stress Tsai-Wu interactive criterion retained as a comparative
   anisotropic sensitivity check alongside the legacy shared-constants v2.1.0
   parameter dictionary (INCONEL_718_PROPS).
"""

from __future__ import annotations

import math
import numpy as np

KSI_TO_MPA = 6.894757

# Legacy anisotropic plane-stress Tsai-Wu parameters mirrored in
# data/shared_physical_constants.json (schema v2.1.0). Retained strictly for
# cross-repository shared-constants compliance and comparative sensitivity;
# no primary source is cited for these anisotropic values, and X_T/Y_T lie
# below the AMS 5662/5663 room-temperature minimum 0.2% yield (1034.2 MPa).
INCONEL_718_PROPS = {
    "X_T": 965.0,
    "X_C": 1100.0,
    "Y_T": 860.0,
    "Y_C": 980.0,
    "S_13": 550.0,
}

# Literature-verified Inconel 718 (UNS N07718) properties.
INCONEL_718_VERIFIED_PROPS = {
    "material": "Inconel 718 (UNS N07718)",
    "Sy_RT_min_MPa": 150.0 * KSI_TO_MPA,            # 1034.21 MPa, SMC-045 AMS 5662/5663 min
    "Su_RT_min_MPa": 180.0 * KSI_TO_MPA,            # 1241.06 MPa, SMC-045 AMS 5662/5663 conservative min
    "Su_RT_bar_min_MPa": 185.0 * KSI_TO_MPA,        # 1275.53 MPa, SMC-045 AMS 5662/5663 bar min
    "Sy_922K_1200F_min_MPa": 125.0 * KSI_TO_MPA,    # 861.84 MPa, SMC-045 AMS 5662/5663 1200 F min
    "Sy_978K_1300F_typ_MPa": 135.0 * KSI_TO_MPA,    # 930.79 MPa, SMC-045 Table 19 typical
    "Sy_1030K_ARC_MPa": 940.0,                      # ~940 MPa, Sorbom et al. 2015 Sec. 5.5.1 (citing SMC-045)
    "Sy_1033K_1400F_typ_MPa": 116.0 * KSI_TO_MPA,   # 799.79 MPa, SMC-045 Table 19 typical (1033 K)
    "rho_kg_m3": 8190.0,                            # 8.19 g/cm^3, Special Metals SMC-045
    "E_RT_Pa": 200.0e9,                             # 200 GPa at RT, Special Metals SMC-045
    "E_1030K_Pa": 160.0e9,                          # ~160 GPa at ~1030 K, Special Metals SMC-045
    "nu": 0.29,                                     # Poisson's ratio, Special Metals SMC-045
}


def compute_principal_stresses_plane(sigma_1, sigma_2, tau_13):
    """Return sorted 3D principal stresses (s_max, s_mid, s_min) for plane stress (s1, s2, tau)."""
    avg = 0.5 * (sigma_1 + sigma_2)
    rad = math.sqrt((0.5 * (sigma_1 - sigma_2)) ** 2 + tau_13 ** 2)
    p1 = avg + rad
    p2 = avg - rad
    return tuple(sorted((p1, p2, 0.0), reverse=True))


def evaluate_von_mises(sigma_1, sigma_2, tau_13):
    """Isotropic von Mises equivalent stress for plane-stress state (sigma_1, sigma_2, tau_13)."""
    return np.sqrt(sigma_1 ** 2 - sigma_1 * sigma_2 + sigma_2 ** 2 + 3.0 * (tau_13 ** 2))


def evaluate_tresca_stress_intensity(sigma_1, sigma_2, tau_13):
    """ASME BPVC Section III Tresca stress intensity S_int = sigma_max - sigma_min."""
    s_max, _, s_min = compute_principal_stresses_plane(
        float(sigma_1), float(sigma_2), float(tau_13)
    )
    return float(s_max - s_min)


def compute_asme_sm_allowable(Sy_MPa, Su_MPa=None):
    """ASME BPVC Section III Div. 1 primary membrane allowable S_m = min(2/3 Sy, 1/3 Su)."""
    sm_y = (2.0 / 3.0) * float(Sy_MPa)
    if Su_MPa is not None:
        return min(sm_y, (1.0 / 3.0) * float(Su_MPa))
    return sm_y


def evaluate_isotropic_margins(sigma_1, sigma_2, tau_13, Sy_MPa, Su_MPa=None):
    """Evaluate von Mises, Tresca stress intensity, yield FoS, and ASME Section III margins."""
    vm = float(evaluate_von_mises(sigma_1, sigma_2, tau_13))
    tresca = evaluate_tresca_stress_intensity(sigma_1, sigma_2, tau_13)
    sm = compute_asme_sm_allowable(Sy_MPa, Su_MPa=Su_MPa)
    # ASME BPVC Sec. III Appendix F Level D faulted primary membrane limit: min(2.4*S_m, 0.7*S_u) or Sy
    level_d_pm = min(2.4 * sm, 0.7 * float(Su_MPa)) if Su_MPa is not None else float(Sy_MPa)
    return {
        "von_mises_MPa": vm,
        "tresca_intensity_MPa": tresca,
        "Sy_MPa": float(Sy_MPa),
        "yield_fos_von_mises": float(Sy_MPa) / vm if vm > 0.0 else float("inf"),
        "yield_fos_tresca": float(Sy_MPa) / tresca if tresca > 0.0 else float("inf"),
        "asme_Sm_MPa": sm,
        "asme_Pm_margin_Sm_over_Tresca": sm / tresca if tresca > 0.0 else float("inf"),
        "asme_LevelD_Pm_allowable_MPa": level_d_pm,
        "asme_LevelD_margin": level_d_pm / tresca if tresca > 0.0 else float("inf"),
    }


def compute_tsai_wu_coefficients(props=None):
    """Compute 2D plane-stress Tsai-Wu strength tensor coefficients."""
    p = props or INCONEL_718_PROPS
    X_T, X_C = p["X_T"], p["X_C"]
    Y_T, Y_C = p["Y_T"], p["Y_C"]
    S_13 = p["S_13"]
    return {
        "F_1": (1.0 / X_T) - (1.0 / X_C),
        "F_11": 1.0 / (X_T * X_C),
        "F_2": (1.0 / Y_T) - (1.0 / Y_C),
        "F_22": 1.0 / (Y_T * Y_C),
        "F_66": 1.0 / (S_13 ** 2),
        "F_12": -0.5 * np.sqrt((1.0 / (X_T * X_C)) * (1.0 / (Y_T * Y_C))),
    }


def evaluate_failure_index(sigma_1, sigma_2, tau_13, coeffs=None):
    """Evaluate 2D plane-stress Tsai-Wu failure index FI(sigma_1, sigma_2, tau_13)."""
    c = coeffs or compute_tsai_wu_coefficients()
    return (
        c["F_1"] * sigma_1
        + c["F_2"] * sigma_2
        + c["F_11"] * (sigma_1 ** 2)
        + c["F_22"] * (sigma_2 ** 2)
        + 2.0 * c["F_12"] * sigma_1 * sigma_2
        + c["F_66"] * (tau_13 ** 2)
    )


def solve_strength_reserve_ratio(sigma_1, sigma_2, tau_13, coeffs=None):
    """Solve quadratic A*SRR^2 + B*SRR - 1 = 0 for proportional 2D Tsai-Wu reserve ratio."""
    c = coeffs or compute_tsai_wu_coefficients()
    A = (
        c["F_11"] * (sigma_1 ** 2)
        + c["F_22"] * (sigma_2 ** 2)
        + 2.0 * c["F_12"] * sigma_1 * sigma_2
        + c["F_66"] * (tau_13 ** 2)
    )
    B = c["F_1"] * sigma_1 + c["F_2"] * sigma_2
    if A <= 0:
        return float("inf")
    disc = B ** 2 + 4.0 * A
    return (-B + np.sqrt(disc)) / (2.0 * A) if disc >= 0 else float("nan")
