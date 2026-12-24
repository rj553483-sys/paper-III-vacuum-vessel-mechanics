#!/usr/bin/env python3
"""Publication-grade figure generator for Paper III: Vacuum Vessel Tsai-Wu Mechanics."""
import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Deterministic SVG output: stable element IDs across runs (matplotlib >= 3.x)
matplotlib.rcParams['svg.hashsalt'] = 'paper-III-vacuum-vessel-mechanics'
SVG_METADATA = {'Date': None, 'Creator': None}
import matplotlib.patches as mpatches
import numpy as np

plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.titlesize': 11.5, 'axes.titleweight': 'bold',
    'axes.labelsize': 10.5, 'axes.labelweight': 'bold', 'xtick.labelsize': 9.5, 'ytick.labelsize': 9.5,
    'legend.fontsize': 8.2, 'legend.frameon': True, 'legend.framealpha': 0.94, 'legend.edgecolor': '#cbd5e1',
    'axes.grid': True, 'grid.color': '#e2e8f0', 'grid.linestyle': '--', 'grid.linewidth': 0.7,
    'axes.spines.top': False, 'figure.facecolor': 'white', 'axes.facecolor': 'white',
    'savefig.bbox': 'tight', 'savefig.pad_inches': 0.15,
})
NAVY, BLUE, TEAL, CRIMSON, AMBER, SLATE = '#0f172a', '#1d4ed8', '#0f766e', '#b91c1c', '#b45309', '#475569'

from src.utils import (
    compute_tsai_wu_coefficients, evaluate_failure_index, solve_strength_reserve_ratio
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
FIG_DIR = os.path.join(ROOT, 'figures')
os.makedirs(FIG_DIR, exist_ok=True)

coeffs = compute_tsai_wu_coefficients()
s1_0, s2_0, t13_0 = -158.5, -110.0, 180.0

daf = np.linspace(0.8, 3.1, 400)
fi = np.array([evaluate_failure_index(s1_0*d, s2_0*d, t13_0*d, coeffs) for d in daf])
srr = np.array([solve_strength_reserve_ratio(s1_0*d, s2_0*d, t13_0*d, coeffs) for d in daf])

fi_1 = evaluate_failure_index(s1_0, s2_0, t13_0, coeffs)
srr_1 = solve_strength_reserve_ratio(s1_0, s2_0, t13_0, coeffs)
fi_185 = evaluate_failure_index(s1_0*1.85, s2_0*1.85, t13_0*1.85, coeffs)
srr_185 = solve_strength_reserve_ratio(s1_0*1.85, s2_0*1.85, t13_0*1.85, coeffs)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 4.9), dpi=300)

l1, = ax1.plot(daf, fi, color=CRIMSON, lw=2.5, label=r'Tsai-Wu Failure Index $FI$')
ax1.axhline(1.0, color=CRIMSON, ls='--', lw=1.4, label=r'Anisotropic Yield Limit ($FI = 1.0$)')
ax1.set_xlabel('Dynamic Amplification Factor (DAF)')
ax1.set_ylabel(r'Tsai-Wu Failure Index $FI$', color=CRIMSON)
ax1.tick_params(axis='y', labelcolor=CRIMSON)
ax1.set_xlim(0.8, 3.1)
ax1.set_ylim(0, 1.22)

ax1b = ax1.twinx()
ax1b.spines['top'].set_visible(False)
l2, = ax1b.plot(daf, srr, color=BLUE, lw=2.5, ls='-.', label='Strength Reserve Ratio (SRR)')
ax1b.set_ylabel('Strength Reserve Ratio (SRR)', color=BLUE)
ax1b.tick_params(axis='y', labelcolor=BLUE)
ax1b.set_ylim(0.5, 4.1)
ax1b.grid(False)

ax1.scatter([1.0, 1.85], [fi_1, fi_185], color=NAVY, s=55, zorder=6)
ax1.annotate(f'Static (DAF=1.00)\nFI = {fi_1:.4f}, SRR = {srr_1:.4f}',
             xy=(1.0, fi_1), xytext=(1.22, 0.14), fontsize=8.2, fontweight='bold',
             arrowprops=dict(arrowstyle='->', color=NAVY, lw=1.2),
             bbox=dict(boxstyle='round,pad=0.25', fc='white', ec=NAVY, alpha=0.94))
ax1.annotate(f'Resonant Halo (DAF=1.85)\nFI = {fi_185:.4f}, SRR = {srr_185:.4f}',
             xy=(1.85, fi_185), xytext=(1.68, 0.72), fontsize=8.2, fontweight='bold', color=CRIMSON,
             arrowprops=dict(arrowstyle='->', color=CRIMSON, lw=1.2),
             bbox=dict(boxstyle='round,pad=0.25', fc='white', ec=CRIMSON, alpha=0.94))

ax1.legend([l1, l2], [l1.get_label(), l2.get_label()], loc='upper left', fontsize=8.2)
ax1.set_title('(a) Failure Index & Reserve Ratio vs. Halo DAF')

s1_grid = np.linspace(-1200, 1100, 300)
t13_grid = np.linspace(-650, 650, 300)
S1, T13 = np.meshgrid(s1_grid, t13_grid)
FI_static = evaluate_failure_index(S1, s2_0 * 1.0, T13, coeffs)
FI_res = evaluate_failure_index(S1, s2_0 * 1.85, T13, coeffs)

ax2.contourf(S1, T13, FI_res, levels=[0, 1.0], colors=['#ecfdf5'], alpha=0.7)
ax2.contour(S1, T13, FI_static, levels=[1.0], colors=[BLUE], linestyles='--', linewidths=1.8)
ax2.contour(S1, T13, FI_res, levels=[1.0], colors=[CRIMSON], linewidths=2.2)

d_traj = np.linspace(0, srr_1, 100)
ax2.plot(s1_0 * d_traj, t13_0 * d_traj, color=NAVY, lw=2.0, ls=':')
ax2.scatter([s1_0, s1_0*1.85], [t13_0, t13_0*1.85], color=[BLUE, CRIMSON], s=60, zorder=6)
ax2.annotate('DAF=1.00', xy=(s1_0, t13_0), xytext=(s1_0-340, t13_0-130), fontsize=8.3, fontweight='bold', color=BLUE,
             arrowprops=dict(arrowstyle='->', color=BLUE, lw=1.1))
ax2.annotate('DAF=1.85\n(Resonant)', xy=(s1_0*1.85, t13_0*1.85), xytext=(s1_0*1.85+170, t13_0*1.85+75),
             fontsize=8.3, fontweight='bold', color=CRIMSON,
             arrowprops=dict(arrowstyle='->', color=CRIMSON, lw=1.1))

h_handles = [
    mpatches.Patch(color='#ecfdf5', label=r'Safe Elastic Domain ($FI < 1$)'),
    plt.Line2D([0], [0], color=BLUE, ls='--', lw=1.8, label=r'Yield Surface ($\sigma_2=-110$ MPa)'),
    plt.Line2D([0], [0], color=CRIMSON, lw=2.2, label=r'Yield Surface ($\sigma_2=-203.5$ MPa)'),
    plt.Line2D([0], [0], color=NAVY, ls=':', lw=2.0, label='Halo Load Trajectory'),
]
ax2.legend(handles=h_handles, loc='lower right', fontsize=8.0)
ax2.set_xlabel(r'Principal Normal Stress $\sigma_1$ (MPa)')
ax2.set_ylabel(r'Transverse Shear Stress $\tau_{13}$ (MPa)')
ax2.set_title('(b) Inconel 718 3D Anisotropic Tsai-Wu Envelope')

fig.suptitle('Paper III: Vacuum Vessel Inconel 718 Shear Key Pin Structural Reserves (1.8 MA Halo)',
             fontsize=12.5, fontweight='bold', y=1.02)
plt.tight_layout()
fig.savefig(os.path.join(FIG_DIR, 'figure1_300dpi.png'), dpi=300)
fig.savefig(os.path.join(FIG_DIR, 'figure1_vector.svg'), metadata=SVG_METADATA)
plt.close(fig)
print("Paper III OK")
