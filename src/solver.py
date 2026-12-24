"""Paper III vacuum-vessel thin-shell & shear-key pin disruption mechanics solver.

Implements a first-principles 2D thin-shell + SDOF transient structural screening
model for an ARC-class Inconel 718 vacuum vessel under asymmetric (n = 1) halo
currents:
  1. Electromagnetic Lorentz surface pressure p_EM = K_peak * B_0 and net lateral
     force F_lat = 0.5 * (TPF - 1) * I_halo * B_0 * (2 * a) derived directly from
     (I_halo, TPF, B_0, R_0, a).
  2. Timoshenko clamped thin-shell vessel wall stresses (membrane + edge bending +
     transverse shear) and 18-sector shear-key pin stresses (cantilever bending +
     bearing compression + Jourawski circular-section transverse shear).
  3. Genuine SDOF mass-stiffness-damping modal properties (m_eff from vessel shell
     mass, k_eff from 18 Timoshenko-beam/shear Inconel 718 support pins), steady-state
     harmonic transfer function DAF_harm(f), and transient half-sine / exponential
     disruption pulse integration via scipy.integrate.solve_ivp.
  4. True 3-grid time-step Richardson extrapolation & Roache GCI (Newmark-beta,
     beta = 1/4, gamma = 1/2, N = 200, 400, 800) with cubic Hermite peak detection.
  5. Primary isotropic ductile qualification (von Mises, Tresca stress intensity,
     Special Metals SMC-045 RT yield 1034.2 MPa, ARC Sorbom 2015 1030 K yield 940 MPa,
     SMC-045 1033 K yield 799.8 MPa, and ASME BPVC Section III S_m margins) alongside
     comparative 2D plane-stress Tsai-Wu evaluation.

Figure policy: this solver does NOT write figures by default. The committed
figures/*_vector.svg are produced solely by scripts/generate_figures.py (the single
deterministic figure builder). Legacy solver-side diagnostic plots are written only
with the explicit flag `--write-figures`, and then only to a scratch directory
(default `scratch/solver_figures/`, git-ignored), never to figures/.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

try:
    from src.utils import (
        INCONEL_718_VERIFIED_PROPS,
        compute_tsai_wu_coefficients,
        evaluate_failure_index,
        evaluate_isotropic_margins,
        evaluate_tresca_stress_intensity,
        evaluate_von_mises,
        solve_strength_reserve_ratio,
    )
except ImportError:
    from utils import (
        INCONEL_718_VERIFIED_PROPS,
        compute_tsai_wu_coefficients,
        evaluate_failure_index,
        evaluate_isotropic_margins,
        evaluate_tresca_stress_intensity,
        evaluate_von_mises,
        solve_strength_reserve_ratio,
    )

# ARC-class vacuum vessel & 18-sector shear-key support geometry
# Primary source: B. N. Sorbom et al., Fusion Eng. Des. 100 (2015) 378-405
# (Table 7 & Sec. 5.5.1: R0=3.3 m, a=1.13 m, B0=9.2 T, Ip=7.8 MA, 18 TF coils,
# 1 cm inner + 3 cm outer Inconel 718 double-walled VV, f_halo=0.40, TPF=2.0).
ARC_VESSEL_GEOMETRY = {
    "R0_m": 3.30,
    "a_m": 1.13,
    "B0_T": 9.2,
    "Ip_MA": 7.8,
    "f_halo_ARC": 0.40,
    "TPF": 2.0,
    "t_inner_m": 0.01,
    "t_outer_m": 0.03,
    "t_wall_m": 0.04,       # Combined structural thickness (1 cm inner + 3 cm outer)
    "N_sectors": 18,        # 18 TF-coil / shear-key support stations
    "d_pin_m": 0.14,        # 140 mm diameter Inconel 718 shear key pin
    "t_lug_m": 0.08,        # 80 mm clevis bearing lug thickness
    "e_pin_m": 0.035,       # 35 mm shear-to-support cantilever eccentricity
    "L_eff_m": 0.18,        # 180 mm effective support pin flexibility length
}


def compute_em_disruption_loads(
    I_halo_MA: float,
    TPF: float = ARC_VESSEL_GEOMETRY["TPF"],
    B0_T: float = ARC_VESSEL_GEOMETRY["B0_T"],
    R0_m: float = ARC_VESSEL_GEOMETRY["R0_m"],
    a_m: float = ARC_VESSEL_GEOMETRY["a_m"],
) -> dict:
    """Compute Lorentz surface pressure p_EM and net n=1 lateral halo force F_lat."""
    I_halo_A = float(I_halo_MA) * 1.0e6
    K_avg = I_halo_A / (2.0 * math.pi * R0_m)
    K_peak = TPF * K_avg
    p_EM_Pa = K_peak * B0_T
    # Net horizontal lateral force from n=1 cosine-peaked poloidal halo current
    # across vertical projection Delta_Z = 2 * a:
    # F_lat = integral_0^{2*pi} K_avg*(TPF-1)*cos^2(phi)*B0*(2*a)*R0 dphi
    F_lat_N = 0.5 * (TPF - 1.0) * I_halo_A * B0_T * (2.0 * a_m)
    return {
        "I_halo_MA": float(I_halo_MA),
        "TPF": float(TPF),
        "B0_T": float(B0_T),
        "K_avg_A_m": K_avg,
        "K_peak_A_m": K_peak,
        "p_EM_MPa": p_EM_Pa / 1.0e6,
        "F_lat_MN": F_lat_N / 1.0e6,
    }


def compute_vessel_shell_stresses(
    p_EM_MPa: float,
    a_m: float = ARC_VESSEL_GEOMETRY["a_m"],
    t_wall_m: float = ARC_VESSEL_GEOMETRY["t_wall_m"],
    nu: float = INCONEL_718_VERIFIED_PROPS["nu"],
) -> dict:
    """Timoshenko clamped thin-shell cylindrical/toroidal vessel stresses under external p_EM."""
    p = float(p_EM_MPa)
    sigma_theta_m = -p * a_m / t_wall_m
    sigma_phi_m = -p * a_m / (2.0 * t_wall_m)
    beta = (3.0 * (1.0 - nu ** 2) / ((a_m ** 2) * (t_wall_m ** 2))) ** 0.25
    lambda_b = 1.0 / beta
    sigma_phi_b = math.sqrt(3.0 / (1.0 - nu ** 2)) * abs(sigma_theta_m)
    sigma_theta_b = nu * sigma_phi_b
    # Compressive extreme fiber at clamped support ring
    sigma_1 = sigma_phi_m - sigma_phi_b
    sigma_2 = sigma_theta_m - sigma_theta_b
    # Clamped edge transverse shear resultant Q0 = p / beta -> parabolic max shear 1.5*Q0/t
    Q0_MN_m = p * lambda_b
    tau_13 = 1.5 * Q0_MN_m / t_wall_m
    return {
        "t_wall_m": float(t_wall_m),
        "lambda_b_m": lambda_b,
        "sigma_theta_membrane_MPa": sigma_theta_m,
        "sigma_phi_membrane_MPa": sigma_phi_m,
        "sigma_phi_bending_MPa": sigma_phi_b,
        "sigma_1_MPa": sigma_1,
        "sigma_2_MPa": sigma_2,
        "tau_13_MPa": tau_13,
    }


def compute_shear_key_pin_stresses(
    F_lat_MN: float,
    N_pins: int = ARC_VESSEL_GEOMETRY["N_sectors"],
    d_pin_m: float = ARC_VESSEL_GEOMETRY["d_pin_m"],
    t_lug_m: float = ARC_VESSEL_GEOMETRY["t_lug_m"],
    e_pin_m: float = ARC_VESSEL_GEOMETRY["e_pin_m"],
) -> dict:
    """Compute peak shear-key pin bending (sigma_1), bearing (sigma_2), and shear (tau_13)."""
    # Cosine-projected n=1 lateral load across N_pins uniformly spaced around the torus:
    # sum_{j=1}^N cos^2(phi_j) = N / 2  =>  peak pin load F_pin = 2 * F_lat / N_pins
    F_pin_N = (2.0 * float(F_lat_MN) * 1.0e6) / float(N_pins)
    A_pin = math.pi * (d_pin_m ** 2) / 4.0
    I_pin = math.pi * (d_pin_m ** 4) / 64.0
    sigma_1_MPa = -(F_pin_N * e_pin_m * (d_pin_m / 2.0) / I_pin) / 1.0e6
    sigma_2_MPa = -(F_pin_N / (d_pin_m * t_lug_m)) / 1.0e6
    # Jourawski peak transverse shear stress for solid circular cross-section: (4/3)*(F/A)
    tau_13_MPa = (4.0 / 3.0) * (F_pin_N / A_pin) / 1.0e6
    return {
        "F_pin_peak_MN": F_pin_N / 1.0e6,
        "A_pin_m2": A_pin,
        "sigma_1_MPa": sigma_1_MPa,
        "sigma_2_MPa": sigma_2_MPa,
        "tau_13_MPa": tau_13_MPa,
    }


def compute_sdof_modal_properties(
    geom: dict | None = None,
    props: dict | None = None,
) -> dict:
    """Derive SDOF effective modal mass m_eff, lateral stiffness k_eff, and natural frequency f_n."""
    g = geom or ARC_VESSEL_GEOMETRY
    p = props or INCONEL_718_VERIFIED_PROPS
    A_vv = 4.0 * (math.pi ** 2) * g["R0_m"] * g["a_m"]
    M_vv = p["rho_kg_m3"] * A_vv * g["t_wall_m"]
    m_eff = 0.5 * M_vv  # n=1 lateral mode participation factor

    E = p["E_1030K_Pa"]
    nu = p["nu"]
    G = E / (2.0 * (1.0 + nu))
    kappa_s = 6.0 * (1.0 + nu) / (7.0 + 6.0 * nu)  # Cowper circular-section shear coefficient
    A_pin = math.pi * (g["d_pin_m"] ** 2) / 4.0
    I_pin = math.pi * (g["d_pin_m"] ** 4) / 64.0
    L_eff = g["L_eff_m"]

    k_shear = kappa_s * G * A_pin / L_eff
    k_bend = 12.0 * E * I_pin / (L_eff ** 3)
    k_pin = 1.0 / (1.0 / k_shear + 1.0 / k_bend)
    k_eff = 0.5 * g["N_sectors"] * k_pin

    omega_n = math.sqrt(k_eff / m_eff)
    f_n = omega_n / (2.0 * math.pi)
    T_n = 1.0 / f_n
    return {
        "M_vv_kg": M_vv,
        "m_eff_kg": m_eff,
        "k_pin_N_m": k_pin,
        "k_eff_N_m": k_eff,
        "omega_n_rad_s": omega_n,
        "f_n_Hz": f_n,
        "T_n_s": T_n,
    }


def sdof_harmonic_daf(freq_Hz: float, f_n_Hz: float, zeta: float = 0.05) -> float:
    """Exact SDOF steady-state harmonic transfer function DAF(f) = 1/sqrt((1-r^2)^2 + (2*zeta*r)^2)."""
    r = float(freq_Hz) / float(f_n_Hz)
    return 1.0 / math.sqrt((1.0 - r ** 2) ** 2 + (2.0 * zeta * r) ** 2)


def sdof_transient_half_sine_daf(
    t_d_s: float,
    m_eff: float,
    k_eff: float,
    zeta: float = 0.05,
) -> float:
    """Integrate SDOF ODE under a half-sine disruption pulse via scipy.integrate.solve_ivp."""
    omega_n = math.sqrt(k_eff / m_eff)
    T_n = 2.0 * math.pi / omega_n
    c_eff = 2.0 * zeta * math.sqrt(k_eff * m_eff)
    t_end = max(2.5 * t_d_s, 2.5 * T_n)

    def rhs(t, y):
        u, v = y
        F = math.sin(math.pi * t / t_d_s) if t <= t_d_s else 0.0
        return [v, (F - c_eff * v - k_eff * u) / m_eff]

    def zero_velocity_event(t, y):
        return y[1]

    zero_velocity_event.direction = 0

    sol = solve_ivp(
        rhs,
        (0.0, t_end),
        [0.0, 0.0],
        method="RK45",
        rtol=1.0e-10,
        atol=1.0e-13,
        max_step=min(t_d_s, T_n) / 40.0,
        events=zero_velocity_event,
    )
    vals = [abs(float(u)) for u in sol.y[0]]
    if sol.y_events and len(sol.y_events[0]) > 0:
        vals.extend(abs(float(ev[0])) for ev in sol.y_events[0])
    return max(vals) * k_eff


def sdof_transient_exponential_daf(
    tau_s: float,
    m_eff: float,
    k_eff: float,
    zeta: float = 0.05,
) -> float:
    """Integrate SDOF ODE under an exponential quench pulse F(t) = (t/tau)*exp(1 - t/tau)."""
    omega_n = math.sqrt(k_eff / m_eff)
    T_n = 2.0 * math.pi / omega_n
    c_eff = 2.0 * zeta * math.sqrt(k_eff * m_eff)
    t_end = max(10.0 * tau_s, 4.0 * T_n)

    def rhs(t, y):
        u, v = y
        F = (t / tau_s) * math.exp(1.0 - t / tau_s)
        return [v, (F - c_eff * v - k_eff * u) / m_eff]

    def zero_velocity_event(t, y):
        return y[1]

    zero_velocity_event.direction = 0

    sol = solve_ivp(
        rhs,
        (0.0, t_end),
        [0.0, 0.0],
        method="RK45",
        rtol=1.0e-10,
        atol=1.0e-13,
        max_step=min(tau_s, T_n) / 40.0,
        events=zero_velocity_event,
    )
    vals = [abs(float(u)) for u in sol.y[0]]
    if sol.y_events and len(sol.y_events[0]) > 0:
        vals.extend(abs(float(ev[0])) for ev in sol.y_events[0])
    return max(vals) * k_eff


def _newmark_half_sine_peak_daf(
    t_d_s: float,
    t_end_s: float,
    n_steps: int,
    m_eff: float,
    k_eff: float,
    zeta: float = 0.05,
) -> float:
    """Unconditionally stable 2nd-order Newmark-beta (beta=1/4, gamma=1/2) with Hermite peak."""
    dt = t_end_s / float(n_steps)
    c_eff = 2.0 * zeta * math.sqrt(k_eff * m_eff)
    beta_nm, gamma_nm = 0.25, 0.5
    c1 = 1.0 / (beta_nm * dt ** 2)
    c2 = 1.0 / (beta_nm * dt)
    c3 = 1.0 / (2.0 * beta_nm) - 1.0
    c4 = gamma_nm / (beta_nm * dt)
    c5 = gamma_nm / beta_nm - 1.0
    c6 = dt * (gamma_nm / (2.0 * beta_nm) - 1.0)
    k_hat = k_eff + c4 * c_eff + c1 * m_eff

    u = v = a = 0.0
    max_u = 0.0
    for i in range(1, n_steps + 1):
        t = i * dt
        F = math.sin(math.pi * t / t_d_s) if t <= t_d_s else 0.0
        rhs = F + m_eff * (c1 * u + c2 * v + c3 * a) + c_eff * (c4 * u + c5 * v + c6 * a)
        u_new = rhs / k_hat
        a_new = c1 * (u_new - u) - c2 * v - c3 * a
        v_new = v + dt * ((1.0 - gamma_nm) * a + gamma_nm * a_new)

        if v * v_new <= 0.0 and i > 1:
            A_q = 6.0 * (u - u_new) + 3.0 * dt * (v + v_new)
            B_q = -6.0 * (u - u_new) - 2.0 * dt * (2.0 * v + v_new)
            C_q = dt * v
            roots = []
            if abs(A_q) > 1.0e-18:
                disc = B_q ** 2 - 4.0 * A_q * C_q
                if disc >= 0.0:
                    sq = math.sqrt(disc)
                    for s in ((-B_q + sq) / (2.0 * A_q), (-B_q - sq) / (2.0 * A_q)):
                        if 0.0 <= s <= 1.0:
                            roots.append(s)
            elif abs(B_q) > 1.0e-18:
                s = -C_q / B_q
                if 0.0 <= s <= 1.0:
                    roots.append(s)
            for s in roots:
                u_s = (
                    (2.0 * s ** 3 - 3.0 * s ** 2 + 1.0) * u
                    + (s ** 3 - 2.0 * s ** 2 + s) * dt * v
                    + (-2.0 * s ** 3 + 3.0 * s ** 2) * u_new
                    + (s ** 3 - s ** 2) * dt * v_new
                )
                if abs(u_s) > max_u:
                    max_u = abs(u_s)
        if abs(u_new) > max_u:
            max_u = abs(u_new)
        u, v, a = u_new, v_new, a_new
    return max_u * k_eff


def run_time_step_gci_study(
    t_d_s: float,
    m_eff: float,
    k_eff: float,
    zeta: float = 0.05,
    n_coarse: int = 200,
) -> dict:
    """True 3-grid time-step Richardson extrapolation & Roache GCI (r = 2, F_s = 1.25)."""
    omega_n = math.sqrt(k_eff / m_eff)
    T_n = 2.0 * math.pi / omega_n
    t_end = max(2.0 * T_n, 2.0 * t_d_s)

    n3, n2, n1 = n_coarse, 2 * n_coarse, 4 * n_coarse
    phi3 = _newmark_half_sine_peak_daf(t_d_s, t_end, n3, m_eff, k_eff, zeta)
    phi2 = _newmark_half_sine_peak_daf(t_d_s, t_end, n2, m_eff, k_eff, zeta)
    phi1 = _newmark_half_sine_peak_daf(t_d_s, t_end, n1, m_eff, k_eff, zeta)
    ref_ivp = sdof_transient_half_sine_daf(t_d_s, m_eff, k_eff, zeta)

    r = 2.0
    Fs = 1.25
    e32 = phi3 - phi2
    e21 = phi2 - phi1
    p_obs = math.log(abs(e32 / e21)) / math.log(r)
    gci_23_pct = Fs * abs(e32 / phi2) / (r ** p_obs - 1.0) * 100.0
    gci_12_pct = Fs * abs(e21 / phi1) / (r ** p_obs - 1.0) * 100.0
    asymp_ratio = gci_23_pct / ((r ** p_obs) * gci_12_pct)
    phi_ext = (r ** p_obs * phi1 - phi2) / (r ** p_obs - 1.0)

    return {
        "method": "Newmark-beta (beta=0.25, gamma=0.5) 3-grid time-step refinement",
        "pulse_duration_ms": t_d_s * 1.0e3,
        "refinement_ratio_r": r,
        "safety_factor_Fs": Fs,
        "steps": {"N3_coarse": n3, "N2_medium": n2, "N1_fine": n1},
        "dt_us": {
            "dt3": (t_end / n3) * 1.0e6,
            "dt2": (t_end / n2) * 1.0e6,
            "dt1": (t_end / n1) * 1.0e6,
        },
        "daf_values": {"phi3": phi3, "phi2": phi2, "phi1": phi1, "richardson_extrapolated": phi_ext, "solve_ivp_ref": ref_ivp},
        "observed_order_p": p_obs,
        "GCI_23_percent": gci_23_pct,
        "GCI_12_percent": gci_12_pct,
        "asymptotic_range_ratio": asymp_ratio,
    }


def run_halo_current_sweep(
    I_halo_MA: float = 1.8,
    zeta: float = 0.05,
    geom: dict | None = None,
    props: dict | None = None,
) -> pd.DataFrame:
    """Run 50-200 Hz halo excitation sweep using first-principles EM loads and SDOF ODEs.

    At each characteristic frequency f (half-sine pulse duration t_d = 1 / (2*f)):
      - Computes EM Lorentz pressure p_EM and net n=1 lateral force F_lat from I_halo_MA.
      - Computes shear-key pin stresses (bending sigma_1, bearing sigma_2, Jourawski shear tau_13)
        and Timoshenko thin-shell vessel wall stresses.
      - Computes genuine SDOF transient half-sine DAF_trans(f) via scipy.integrate.solve_ivp
        and steady-state harmonic transfer function DAF_harm(f).
      - Evaluates isotropic von Mises, Tresca stress intensity, yield factors of safety
        against Sorbom (2015) 1030 K yield (940 MPa) and SMC-045 RT minimum yield (1034.2 MPa),
        ASME BPVC Section III primary membrane S_m margin, and comparative 2D Tsai-Wu FI/SRR.
    """
    g = geom or ARC_VESSEL_GEOMETRY
    p = props or INCONEL_718_VERIFIED_PROPS

    loads = compute_em_disruption_loads(I_halo_MA, g["TPF"], g["B0_T"], g["R0_m"], g["a_m"])
    pin_static = compute_shear_key_pin_stresses(
        loads["F_lat_MN"], g["N_sectors"], g["d_pin_m"], g["t_lug_m"], g["e_pin_m"]
    )
    wall_static = compute_vessel_shell_stresses(loads["p_EM_MPa"], g["a_m"], g["t_wall_m"], p["nu"])
    modal = compute_sdof_modal_properties(g, p)

    s1_0, s2_0, t13_0 = pin_static["sigma_1_MPa"], pin_static["sigma_2_MPa"], pin_static["tau_13_MPa"]
    w1_0, w2_0, wt_0 = wall_static["sigma_1_MPa"], wall_static["sigma_2_MPa"], wall_static["tau_13_MPa"]

    freqs = np.linspace(50.0, 200.0, 31)
    rows = []
    for f in freqs:
        t_d = 1.0 / (2.0 * float(f))
        daf_trans = sdof_transient_half_sine_daf(t_d, modal["m_eff_kg"], modal["k_eff_N_m"], zeta)
        daf_harm = sdof_harmonic_daf(float(f), modal["f_n_Hz"], zeta)

        s1, s2, t13 = s1_0 * daf_trans, s2_0 * daf_trans, t13_0 * daf_trans
        w1, w2, wt = w1_0 * daf_trans, w2_0 * daf_trans, wt_0 * daf_trans

        iso_1030 = evaluate_isotropic_margins(s1, s2, t13, p["Sy_1030K_ARC_MPa"])
        iso_rt = evaluate_isotropic_margins(s1, s2, t13, p["Sy_RT_min_MPa"], p["Su_RT_min_MPa"])
        wall_vm = float(evaluate_von_mises(w1, w2, wt))
        wall_tresca = evaluate_tresca_stress_intensity(w1, w2, wt)

        f_tw = float(evaluate_failure_index(s1, s2, t13))
        srr_tw = float(solve_strength_reserve_ratio(s1, s2, t13))

        rows.append({
            "frequency_Hz": round(float(f), 1),
            "pulse_duration_ms": round(t_d * 1.0e3, 3),
            "halo_current_MA": round(float(I_halo_MA), 3),
            "p_EM_MPa": round(loads["p_EM_MPa"], 4),
            "F_lat_MN": round(loads["F_lat_MN"], 4),
            "DAF_transient": round(daf_trans, 4),
            "DAF_harmonic": round(daf_harm, 4),
            "sigma_1_MPa": round(s1, 2),
            "sigma_2_MPa": round(s2, 2),
            "tau_13_MPa": round(t13, 2),
            "von_mises_pin_MPa": round(iso_1030["von_mises_MPa"], 2),
            "tresca_pin_MPa": round(iso_1030["tresca_intensity_MPa"], 2),
            "yield_FoS_1030K_vM": round(iso_1030["yield_fos_von_mises"], 4),
            "yield_FoS_RT_vM": round(iso_rt["yield_fos_von_mises"], 4),
            "ASME_Sm_margin_1030K": round(iso_1030["asme_Pm_margin_Sm_over_Tresca"], 4),
            "von_mises_wall_MPa": round(wall_vm, 2),
            "tresca_wall_MPa": round(wall_tresca, 2),
            "failure_index_f_TW_2D": round(f_tw, 4),
            "strength_reserve_ratio_SRR_2D": round(srr_tw, 4),
        })
    return pd.DataFrame(rows)


def generate_diagnostic_figures(png_path: str, svg_path: str) -> None:
    """Opt-in scratch diagnostic plot (committed figures are built by scripts/generate_figures.py)."""
    df = run_halo_current_sweep(1.8)
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)
    ax.plot(df["frequency_Hz"], df["von_mises_pin_MPa"], color="#dc2626", lw=2.2, label="Pin von Mises (1.8 MA transient)")
    ax.plot(df["frequency_Hz"], df["tresca_pin_MPa"], color="#1d4ed8", lw=1.8, ls="--", label="Pin Tresca S_int (1.8 MA transient)")
    ax.axhline(INCONEL_718_VERIFIED_PROPS["Sy_1030K_ARC_MPa"], color="#0f172a", ls=":", lw=1.4, label="ARC 1030 K Yield (940 MPa)")
    ax.set_xlabel("Halo Pulse Characteristic Frequency f = 1/(2 t_d) (Hz)", fontsize=10, fontweight="bold")
    ax.set_ylabel("Equivalent Stress (MPa)", fontsize=10, fontweight="bold")
    ax.set_title("2D Thin-Shell + SDOF Transient Disruption Screening (Diagnostic)", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls=":", alpha=0.6)
    ax.legend(loc="best", fontsize=8.5)
    fig.tight_layout()
    plt.savefig(png_path, dpi=300, bbox_inches="tight")
    plt.savefig(svg_path, format="svg", bbox_inches="tight")
    plt.close()


def _resolve_figure_dir(raw_dir: str, repo_base: str) -> str:
    """Resolve scratch figure directory and refuse to write into committed figures/."""
    committed = os.path.realpath(os.path.join(repo_base, "figures"))
    target = os.path.realpath(
        raw_dir if os.path.isabs(raw_dir) else os.path.join(repo_base, raw_dir)
    )
    if target == committed or target.startswith(committed + os.sep):
        raise ValueError(
            f"refusing to write into committed figures/ directory ({committed}); "
            "use scripts/generate_figures.py to rebuild committed vector figures, or "
            "pass a scratch path such as --figure-dir scratch/solver_figures"
        )
    return target


def build_benchmark_summary(df_nom: pd.DataFrame) -> dict:
    """Build complete ground-truth benchmark summary JSON from first-principles runs."""
    g = ARC_VESSEL_GEOMETRY
    p = INCONEL_718_VERIFIED_PROPS
    modal = compute_sdof_modal_properties(g, p)

    # Nominal 1.8 MA case
    loads_nom = compute_em_disruption_loads(1.8, g["TPF"], g["B0_T"], g["R0_m"], g["a_m"])
    pin_nom = compute_shear_key_pin_stresses(loads_nom["F_lat_MN"], g["N_sectors"], g["d_pin_m"], g["t_lug_m"], g["e_pin_m"])
    wall_nom = compute_vessel_shell_stresses(loads_nom["p_EM_MPa"], g["a_m"], g["t_wall_m"], p["nu"])

    # Peak transient row in 50-200 Hz sweep
    peak_idx = int(df_nom["DAF_transient"].idxmax())
    peak_row = df_nom.iloc[peak_idx]
    daf_peak = float(peak_row["DAF_transient"])
    t_d_peak = float(peak_row["pulse_duration_ms"]) * 1.0e-3

    # Exponential quench pulse cross-check (tau = 0.4 * T_n)
    daf_exp = sdof_transient_exponential_daf(0.4 * modal["T_n_s"], modal["m_eff_kg"], modal["k_eff_N_m"], 0.05)

    # True 3-grid time-step Roache GCI at the peak transient pulse duration
    gci = run_time_step_gci_study(t_d_peak, modal["m_eff_kg"], modal["k_eff_N_m"], zeta=0.05, n_coarse=200)

    # Static & peak-transient isotropic margins (nominal 1.8 MA)
    iso_nom_static_1030 = evaluate_isotropic_margins(
        pin_nom["sigma_1_MPa"], pin_nom["sigma_2_MPa"], pin_nom["tau_13_MPa"], p["Sy_1030K_ARC_MPa"]
    )
    iso_nom_peak_1030 = evaluate_isotropic_margins(
        pin_nom["sigma_1_MPa"] * daf_peak, pin_nom["sigma_2_MPa"] * daf_peak, pin_nom["tau_13_MPa"] * daf_peak, p["Sy_1030K_ARC_MPa"]
    )
    iso_nom_peak_rt = evaluate_isotropic_margins(
        pin_nom["sigma_1_MPa"] * daf_peak, pin_nom["sigma_2_MPa"] * daf_peak, pin_nom["tau_13_MPa"] * daf_peak, p["Sy_RT_min_MPa"], p["Su_RT_min_MPa"]
    )
    iso_nom_peak_1033 = evaluate_isotropic_margins(
        pin_nom["sigma_1_MPa"] * daf_peak, pin_nom["sigma_2_MPa"] * daf_peak, pin_nom["tau_13_MPa"] * daf_peak, p["Sy_1033K_1400F_typ_MPa"]
    )

    # Comparative 2D plane-stress Tsai-Wu (nominal 1.8 MA)
    fi_static_tw = float(evaluate_failure_index(pin_nom["sigma_1_MPa"], pin_nom["sigma_2_MPa"], pin_nom["tau_13_MPa"]))
    srr_static_tw = float(solve_strength_reserve_ratio(pin_nom["sigma_1_MPa"], pin_nom["sigma_2_MPa"], pin_nom["tau_13_MPa"]))
    fi_peak_tw = float(evaluate_failure_index(pin_nom["sigma_1_MPa"] * daf_peak, pin_nom["sigma_2_MPa"] * daf_peak, pin_nom["tau_13_MPa"] * daf_peak))
    srr_peak_tw = float(solve_strength_reserve_ratio(pin_nom["sigma_1_MPa"] * daf_peak, pin_nom["sigma_2_MPa"] * daf_peak, pin_nom["tau_13_MPa"] * daf_peak))

    # ARC worst-case unmitigated disruption benchmark (Sorbom et al. 2015: f_halo=0.40, Ip=7.8 MA -> 3.12 MA)
    I_arc = g["f_halo_ARC"] * g["Ip_MA"]
    loads_arc = compute_em_disruption_loads(I_arc, g["TPF"], g["B0_T"], g["R0_m"], g["a_m"])
    pin_arc = compute_shear_key_pin_stresses(loads_arc["F_lat_MN"], g["N_sectors"], g["d_pin_m"], g["t_lug_m"], g["e_pin_m"])
    wall_arc_4cm = compute_vessel_shell_stresses(loads_arc["p_EM_MPa"], g["a_m"], g["t_wall_m"], p["nu"])
    wall_arc_1cm = compute_vessel_shell_stresses(loads_arc["p_EM_MPa"], g["a_m"], g["t_inner_m"], p["nu"])
    iso_arc_pin_peak = evaluate_isotropic_margins(
        pin_arc["sigma_1_MPa"] * daf_peak, pin_arc["sigma_2_MPa"] * daf_peak, pin_arc["tau_13_MPa"] * daf_peak, p["Sy_1030K_ARC_MPa"]
    )
    iso_arc_wall_1cm_peak = evaluate_isotropic_margins(
        wall_arc_1cm["sigma_1_MPa"] * daf_peak, wall_arc_1cm["sigma_2_MPa"] * daf_peak, wall_arc_1cm["tau_13_MPa"] * daf_peak, p["Sy_1030K_ARC_MPa"]
    )

    return {
        "schema_version": "3.0.0",
        "paper_title": "Evaluating Vacuum Vessel Structural Reserves Under Asymmetric Halo Currents Using Thin-Shell & SDOF Transient Mechanics",
        "scope_model": "2D thin-shell vessel + 18-sector shear-key pin + SDOF transient ODE screening (NOT 3D structural FEM)",
        "target_journal": "Fusion Engineering and Design",
        "author": "Jacob James Rasmussen (ORCID: 0009-0009-7084-6523)",
        "material": p["material"],
        "material_allowables_MPa": {
            "Sy_RT_min_SMC045": round(p["Sy_RT_min_MPa"], 2),
            "Su_RT_min_SMC045": round(p["Su_RT_min_MPa"], 2),
            "Sy_1030K_ARC_Sorbom2015": p["Sy_1030K_ARC_MPa"],
            "Sy_1033K_1400F_SMC045_Table19": round(p["Sy_1033K_1400F_typ_MPa"], 2),
            "ASME_Sm_1030K_yield_bound": round(iso_nom_peak_1030["asme_Sm_MPa"], 2),
            "ASME_Sm_RT_min": round(iso_nom_peak_rt["asme_Sm_MPa"], 2),
        },
        "geometry_and_em_inputs": g,
        "sdof_modal_properties": {
            "M_vv_kg": round(modal["M_vv_kg"], 1),
            "m_eff_kg": round(modal["m_eff_kg"], 1),
            "k_eff_N_m": round(modal["k_eff_N_m"], 1),
            "f_n_Hz": round(modal["f_n_Hz"], 2),
            "T_n_ms": round(modal["T_n_s"] * 1.0e3, 3),
            "damping_ratio_zeta": 0.05,
        },
        "nominal_1p8_MA_case": {
            "halo_current_MA": 1.8,
            "p_EM_MPa": round(loads_nom["p_EM_MPa"], 4),
            "F_lat_MN": round(loads_nom["F_lat_MN"], 4),
            "F_pin_peak_MN": round(pin_nom["F_pin_peak_MN"], 4),
            "pin_static_stress_MPa": {
                "sigma_1": round(pin_nom["sigma_1_MPa"], 2),
                "sigma_2": round(pin_nom["sigma_2_MPa"], 2),
                "tau_13": round(pin_nom["tau_13_MPa"], 2),
                "von_mises": round(iso_nom_static_1030["von_mises_MPa"], 2),
                "tresca_intensity": round(iso_nom_static_1030["tresca_intensity_MPa"], 2),
            },
            "wall_4cm_static_stress_MPa": {
                "sigma_1": round(wall_nom["sigma_1_MPa"], 2),
                "sigma_2": round(wall_nom["sigma_2_MPa"], 2),
                "tau_13": round(wall_nom["tau_13_MPa"], 2),
                "von_mises": round(float(evaluate_von_mises(wall_nom["sigma_1_MPa"], wall_nom["sigma_2_MPa"], wall_nom["tau_13_MPa"])), 2),
            },
            "peak_transient_sweep_frequency_Hz": float(peak_row["frequency_Hz"]),
            "peak_transient_pulse_duration_ms": float(peak_row["pulse_duration_ms"]),
            "DAF_transient_half_sine_peak": round(daf_peak, 4),
            "DAF_transient_exponential_quench": round(daf_exp, 4),
            "pin_peak_transient_stress_MPa": {
                "sigma_1": round(pin_nom["sigma_1_MPa"] * daf_peak, 2),
                "sigma_2": round(pin_nom["sigma_2_MPa"] * daf_peak, 2),
                "tau_13": round(pin_nom["tau_13_MPa"] * daf_peak, 2),
                "von_mises": round(iso_nom_peak_1030["von_mises_MPa"], 2),
                "tresca_intensity": round(iso_nom_peak_1030["tresca_intensity_MPa"], 2),
            },
            "isotropic_margins_at_peak_transient": {
                "yield_FoS_1030K_ARC_vM": round(iso_nom_peak_1030["yield_fos_von_mises"], 4),
                "yield_FoS_1030K_ARC_Tresca": round(iso_nom_peak_1030["yield_fos_tresca"], 4),
                "yield_FoS_1033K_SMC045_vM": round(iso_nom_peak_1033["yield_fos_von_mises"], 4),
                "yield_FoS_RT_SMC045_vM": round(iso_nom_peak_rt["yield_fos_von_mises"], 4),
                "ASME_Sm_margin_1030K": round(iso_nom_peak_1030["asme_Pm_margin_Sm_over_Tresca"], 4),
                "ASME_LevelD_margin_RT": round(iso_nom_peak_rt["asme_LevelD_margin"], 4),
            },
            "comparative_2d_tsai_wu_legacy_props": {
                "FI_static": round(fi_static_tw, 4),
                "SRR_static": round(srr_static_tw, 4),
                "FI_peak_transient": round(fi_peak_tw, 4),
                "SRR_peak_transient": round(srr_peak_tw, 4),
            },
        },
        "arc_worst_case_3p12_MA_benchmark": {
            "halo_current_MA": round(I_arc, 3),
            "p_EM_MPa": round(loads_arc["p_EM_MPa"], 4),
            "F_lat_MN": round(loads_arc["F_lat_MN"], 4),
            "pin_peak_transient_von_mises_MPa": round(iso_arc_pin_peak["von_mises_MPa"], 2),
            "pin_yield_FoS_1030K_vM": round(iso_arc_pin_peak["yield_fos_von_mises"], 4),
            "wall_1cm_inner_peak_transient_von_mises_MPa": round(iso_arc_wall_1cm_peak["von_mises_MPa"], 2),
            "wall_1cm_inner_yield_FoS_1030K_vM": round(iso_arc_wall_1cm_peak["yield_fos_von_mises"], 4),
            "wall_4cm_combined_static_von_mises_MPa": round(float(evaluate_von_mises(wall_arc_4cm["sigma_1_MPa"], wall_arc_4cm["sigma_2_MPa"], wall_arc_4cm["tau_13_MPa"])), 2),
            "survives_1030K_yield_pin": bool(iso_arc_pin_peak["yield_fos_von_mises"] >= 1.0),
            "survives_1030K_yield_1cm_inner_wall": bool(iso_arc_wall_1cm_peak["yield_fos_von_mises"] >= 1.0),
        },
        "time_step_roache_gci_study": gci,
        "halo_current_frequency_range_Hz": "50-200",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run Paper III vacuum-vessel mechanics solver.")
    parser.add_argument(
        "--write-figures",
        action="store_true",
        help="Write opt-in diagnostic plots to --figure-dir (scratch only; never figures/).",
    )
    parser.add_argument(
        "--figure-dir",
        default=os.path.join("scratch", "solver_figures"),
        help="Destination directory for --write-figures (default: scratch/solver_figures).",
    )
    args = parser.parse_args(argv)

    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fig_out = None
    if args.write_figures:
        try:
            fig_out = _resolve_figure_dir(args.figure_dir, base)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    df = run_halo_current_sweep(1.8)
    df.to_csv(os.path.join(base, "data", "raw_simulation_data.csv"), index=False)

    summary = build_benchmark_summary(df)
    with open(os.path.join(base, "data", "benchmark_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    if fig_out is not None:
        os.makedirs(fig_out, exist_ok=True)
        generate_diagnostic_figures(
            os.path.join(fig_out, "figure1_300dpi.png"),
            os.path.join(fig_out, "figure1_vector.svg"),
        )
        print(f"Diagnostic plot written to {fig_out} (committed figures: scripts/generate_figures.py).")

    nom = summary["nominal_1p8_MA_case"]
    gci = summary["time_step_roache_gci_study"]
    print(
        f"Solver complete: f_n={summary['sdof_modal_properties']['f_n_Hz']} Hz, "
        f"peak DAF_trans={nom['DAF_transient_half_sine_peak']}, "
        f"pin vM={nom['pin_peak_transient_stress_MPa']['von_mises']} MPa, "
        f"FoS_1030K={nom['isotropic_margins_at_peak_transient']['yield_FoS_1030K_ARC_vM']}, "
        f"GCI_12={gci['GCI_12_percent']:.6f}% (p={gci['observed_order_p']:.3f})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
