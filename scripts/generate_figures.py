#!/usr/bin/env python3
"""Deterministic publication figure builder for Paper III (v3.0.0).

Reads first-principles EM disruption loads, Timoshenko thin-shell + shear-key
pin stresses, and SDOF transient ODE outputs directly from src.solver and
writes figures/figure1_vector.svg (committed) and figures/figure1_300dpi.png.
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
FIG_DIR = os.path.join(REPO_ROOT, "figures")
os.makedirs(FIG_DIR, exist_ok=True)

from src.solver import (
    ARC_VESSEL_GEOMETRY,
    compute_em_disruption_loads,
    compute_sdof_modal_properties,
    compute_shear_key_pin_stresses,
    run_halo_current_sweep,
)
from src.utils import (
    INCONEL_718_VERIFIED_PROPS,
    compute_tsai_wu_coefficients,
    evaluate_failure_index,
    evaluate_von_mises,
)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "axes.labelweight": "bold",
    "legend.fontsize": 8.0,
    "axes.grid": True,
    "grid.linestyle": ":",
    "grid.alpha": 0.45,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "svg.hashsalt": "paper-III-fig1",
})
SVG_METADATA = {"Date": None}

NAVY = "#0f172a"
BLUE = "#1d4ed8"
CRIMSON = "#dc2626"
TEAL = "#0f766e"
AMBER = "#d97706"

df = run_halo_current_sweep(1.8)
modal = compute_sdof_modal_properties()
g = ARC_VESSEL_GEOMETRY
p = INCONEL_718_VERIFIED_PROPS

peak_idx = int(df["DAF_transient"].idxmax())
peak_row = df.iloc[peak_idx]
daf_peak = float(peak_row["DAF_transient"])
f_peak = float(peak_row["frequency_Hz"])

loads_18 = compute_em_disruption_loads(1.8)
pin_18 = compute_shear_key_pin_stresses(loads_18["F_lat_MN"])
loads_arc = compute_em_disruption_loads(g["f_halo_ARC"] * g["Ip_MA"])
pin_arc = compute_shear_key_pin_stresses(loads_arc["F_lat_MN"])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.7), dpi=300)

# Panel (a): SDOF Transient DAF & Dynamic Pin Stress vs Halo Pulse Frequency
ax1_r = ax1.twinx()
ax1_r.spines["top"].set_visible(False)

l1 = ax1.plot(
    df["frequency_Hz"],
    df["von_mises_pin_MPa"],
    color=CRIMSON,
    lw=2.3,
    label="Pin von Mises (1.8 MA transient)",
)
l2 = ax1.plot(
    df["frequency_Hz"],
    df["tresca_pin_MPa"],
    color=BLUE,
    lw=1.9,
    ls="--",
    label=r"Pin Tresca $S_{\mathrm{int}}$ (1.8 MA)",
)
l3 = ax1_r.plot(
    df["frequency_Hz"],
    df["DAF_transient"],
    color=TEAL,
    lw=2.0,
    ls="-.",
    label=r"SDOF Transient $\mathrm{DAF}_{\mathrm{trans}}$ (solve_ivp)",
)

ax1.axhline(p["Sy_1030K_ARC_MPa"], color=NAVY, ls=":", lw=1.4, label="ARC 1030 K Yield (940 MPa)")
ax1.axhline(p["Sy_RT_min_MPa"], color="#64748b", ls=(0, (3, 2)), lw=1.1, label="SMC-045 RT Yield (1034 MPa)")
ax1.axhline((2.0 / 3.0) * p["Sy_1030K_ARC_MPa"], color=AMBER, ls="--", lw=1.1, label=r"ASME $S_m$ 1030 K (627 MPa)")

ax1.scatter([f_peak], [peak_row["von_mises_pin_MPa"]], color=CRIMSON, s=55, zorder=6)
ax1.annotate(
    f"Peak transient ({f_peak:.0f} Hz)\nDAF={daf_peak:.3f}, vM={peak_row['von_mises_pin_MPa']:.1f} MPa",
    xy=(f_peak, peak_row["von_mises_pin_MPa"]),
    xytext=(f_peak + 28, peak_row["von_mises_pin_MPa"] + 165),
    fontsize=7.8,
    fontweight="bold",
    color=CRIMSON,
    arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.1),
)

ax1.set_xlabel(r"Halo Pulse Frequency $f = 1/(2 t_d)$ (Hz)")
ax1.set_ylabel("Shear-Key Pin Equivalent Stress (MPa)", color=CRIMSON)
ax1_r.set_ylabel(r"Transient $\mathrm{DAF}_{\mathrm{trans}}$ ($f_n = 159.0$ Hz, $\zeta = 0.05$)", color=TEAL)
ax1.set_ylim(250, 1120)
ax1_r.set_ylim(0.9, 2.0)
ax1.set_title("(a) SDOF Transient Amplification & Pin Stress Margins")

lines_a = l1 + l2 + l3
labels_a = [ln.get_label() for ln in lines_a]
ax1.legend(loc="lower right", fontsize=7.3, frameon=True, facecolor="white")
ax1_r.legend(loc="upper right", fontsize=7.3, frameon=True, facecolor="white")

# Panel (b): Isotropic von Mises & Comparative 2D Plane-Stress Tsai-Wu Envelopes
s1_g = np.linspace(-1250, 1150, 320)
t13_g = np.linspace(-700, 700, 320)
S1, T13 = np.meshgrid(s1_g, t13_g)

s2_peak = pin_18["sigma_2_MPa"] * daf_peak
VM_grid = evaluate_von_mises(S1, s2_peak, T13)
TW_grid = evaluate_failure_index(S1, s2_peak, T13, compute_tsai_wu_coefficients())

ax2.contourf(S1, T13, VM_grid, levels=[0.0, p["Sy_1030K_ARC_MPa"]], colors=["#ecfdf5"], alpha=0.75)
ax2.contour(S1, T13, VM_grid, levels=[p["Sy_1030K_ARC_MPa"]], colors=[NAVY], linewidths=2.2)
ax2.contour(S1, T13, VM_grid, levels=[p["Sy_RT_min_MPa"]], colors=["#64748b"], linestyles="--", linewidths=1.5)
ax2.contour(S1, T13, TW_grid, levels=[1.0], colors=[AMBER], linestyles=":", linewidths=1.9)

s1_18, t_18 = pin_18["sigma_1_MPa"], pin_18["tau_13_MPa"]
s1_arc, t_arc = pin_arc["sigma_1_MPa"], pin_arc["tau_13_MPa"]

ax2.plot([0, s1_arc * daf_peak], [0, t_arc * daf_peak], color=NAVY, lw=1.6, ls=":")
ax2.scatter([s1_18, s1_18 * daf_peak], [t_18, t_18 * daf_peak], color=[BLUE, CRIMSON], s=55, zorder=6)
ax2.scatter([s1_arc * daf_peak], [t_arc * daf_peak], color="#7c2d12", marker="X", s=85, zorder=7)

ax2.annotate(
    "1.8 MA Static",
    xy=(s1_18, t_18),
    xytext=(s1_18 + 120, t_18 - 170),
    fontsize=7.8,
    fontweight="bold",
    color=BLUE,
    arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.0),
)
ax2.annotate(
    "1.8 MA Peak\n(FoS=1.45)",
    xy=(s1_18 * daf_peak, t_18 * daf_peak),
    xytext=(s1_18 * daf_peak + 170, t_18 * daf_peak + 110),
    fontsize=7.8,
    fontweight="bold",
    color=CRIMSON,
    arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.0),
)
ax2.annotate(
    "ARC 3.12 MA Peak\n(Exceeds 940 MPa)",
    xy=(s1_arc * daf_peak, t_arc * daf_peak),
    xytext=(s1_arc * daf_peak - 380, t_arc * daf_peak + 110),
    fontsize=7.8,
    fontweight="bold",
    color="#7c2d12",
    arrowprops=dict(arrowstyle="->", color="#7c2d12", lw=1.0),
)

handles_b = [
    mpatches.Patch(color="#ecfdf5", label="Safe Elastic Domain (vM < 940 MPa)"),
    plt.Line2D([0], [0], color=NAVY, lw=2.2, label="von Mises Yield (1030 K, 940 MPa)"),
    plt.Line2D([0], [0], color="#64748b", ls="--", lw=1.5, label="von Mises Yield (RT, 1034 MPa)"),
    plt.Line2D([0], [0], color=AMBER, ls=":", lw=1.9, label="2D Tsai-Wu (Legacy Props, FI=1)"),
]
ax2.legend(handles=handles_b, loc="lower right", fontsize=7.5, frameon=True, facecolor="white")
ax2.set_xlabel(r"Pin Bending Stress $\sigma_1$ (MPa)")
ax2.set_ylabel(r"Pin Jourawski Shear Stress $\tau_{13}$ (MPa)")
ax2.set_title("(b) Isotropic von Mises vs. 2D Plane-Stress Tsai-Wu Envelopes")

fig.suptitle(
    "Paper III: ARC-Class Inconel 718 Vacuum Vessel & Shear-Key Pin Disruption Screening (2D Thin-Shell + SDOF)",
    fontsize=11.5,
    fontweight="bold",
    y=0.98,
)
plt.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(os.path.join(FIG_DIR, "figure1_300dpi.png"), dpi=300)
fig.savefig(os.path.join(FIG_DIR, "figure1_vector.svg"), metadata=SVG_METADATA)
plt.close(fig)
print("Paper III deterministic figure generated OK")
