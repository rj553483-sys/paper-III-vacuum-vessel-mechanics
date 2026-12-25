# Paper III — Evaluating Vacuum Vessel Structural Reserves Under Asymmetric Halo Currents Using Thin-Shell & SDOF Transient Mechanics

<!-- SCOPE-BOX-START -->
> **Scope & Limitations (v3.0.1 — 2D Structural Screening):**
> - **Claim tested:** Whether an ARC-class Inconel 718 vacuum vessel and 18 shear-key pins survive nominal (1.8 MA) and worst-case (3.12 MA) asymmetric ($n=1$) halo-current impulses under 2D Timoshenko thin-shell + SDOF transient dynamics.
> - **Not proven:** 3D coupled eddy-current/structural FEM, D-shaped poloidal curvature, port-cutout stress concentrations, cyclic fatigue, or neutron-irradiation embrittlement.
> - **What would falsify it:** A 3D coupled EM-structural FEM or experimental VDE disruption test showing local pin/wall stresses exceeding 1030 K yield at $I_{\mathrm{halo}} = 1.8\text{ MA}$ or dynamic amplification departing significantly from the SDOF bound.
<!-- SCOPE-BOX-END -->

![Target Journal](https://img.shields.io/badge/Target%20Journal-Fusion%20Engineering%20%26%20Design-1d4ed8)
![Tests](https://img.shields.io/badge/pytest-26%2F26%20passing-0f766e)
![Material](https://img.shields.io/badge/Material-Inconel%20718%20(UNS%20N07718)-0f172a)
![ORCID](https://img.shields.io/badge/ORCID-0009--0009--7084--6523-475569)
[![CI](https://github.com/rj553483-sys/paper-III-vacuum-vessel-mechanics/actions/workflows/python-test.yml/badge.svg)](https://github.com/rj553483-sys/paper-III-vacuum-vessel-mechanics/actions/workflows/python-test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25610735.svg)](https://doi.org/10.5281/zenodo.25610735) | Concept DOI: [`10.5281/zenodo.25610735`](https://doi.org/10.5281/zenodo.25610735)

**Author:** Jacob J. Rasmussen (ORCID: `0009-0009-7084-6523`)
**Affiliation:** Jacob J. Rasmussen — Independent Researcher, Wisconsin, USA

> [!NOTE]
> **Scope & Status:** Tier 2 — 2D Thin-Shell & SDOF Transient Structural Screening Module (Paper III). **Validity boundary:** First-principles electromagnetic halo-current load derivation ($p_{\mathrm{EM}}$ and $n=1$ lateral force $F_{\mathrm{lat}}$), Timoshenko clamped thin-shell wall stresses, 18-sector shear-key pin stresses, and SDOF transient ODE integration (`scipy.integrate.solve_ivp`). It is **not** a 3D coupled eddy-current/structural FEM analysis and makes no claim of experimental validation.
> **Licensing:** source code, tests and build scripts are released under the **MIT License** (`LICENSE`); manuscript prose, tables and figures are licensed under **CC BY 4.0** unless stated otherwise.
> **Shared constants:** cross-repo parameters are checked against `data/shared_physical_constants.json` (schema v2.1.0) by `src/constants_loader.py` and `tests/test_shared_constants.py`.

---

## Executive Summary (v3.0.1 First-Principles Remediation)
This repository implements a first-principles **2D thin-shell + SDOF transient structural screening solver** for an ARC-class **Inconel 718** vacuum vessel ($R_0 = 3.30\text{ m}$, $a = 1.13\text{ m}$, $B_0 = 9.2\text{ T}$, $t_{\mathrm{wall}} = 0.04\text{ m}$, 18 shear-key pins of diameter $140\text{ mm}$) subjected to asymmetric ($n = 1$, $\mathrm{TPF} = 2.0$) halo currents:
- **Electromagnetic loads:** $p_{\mathrm{EM}} = \mathrm{TPF}\cdot I_{\mathrm{halo}} B_0 / (2\pi R_0)$ and $F_{\mathrm{lat}} = \frac{1}{2}(\mathrm{TPF}-1) I_{\mathrm{halo}} B_0 (2a)$ feed Timoshenko clamped thin-shell and shear-key pin stress calculations directly (zero hard-coded stresses).
- **SDOF modal & transient dynamics:** Vessel shell mass ($M_{\mathrm{vv}} = 48.2\text{ t}$, $m_{\mathrm{eff}} = 24.1\text{ t}$) and 18-pin Timoshenko-shear/bending stiffness ($k_{\mathrm{eff}} = 2.406\times 10^{10}\text{ N/m}$) yield $f_n = 158.99\text{ Hz}$ ($T_n = 6.290\text{ ms}$). Both steady-state harmonic $\mathrm{DAF}_{\mathrm{harm}}(f)$ and transient half-sine / exponential disruption pulses are solved via `scipy.integrate.solve_ivp` ($\zeta = 0.05$).
- **Primary isotropic qualification (ASME BPVC Section III / Special Metals SMC-045 / Sorbom et al. 2015):**
  - **1.8 MA nominal halo:** Peak transient half-sine $\mathrm{DAF}_{\mathrm{trans}} = 1.6469$ ($f = 95\text{ Hz}$, $t_d = 5.263\text{ ms}$) produces pin von Mises **647.52 MPa** (Tresca $S_{\mathrm{int}} = 679.95\text{ MPa}$): **PASSES** 1030 K yield (940 MPa, **FoS = 1.4517**), 1033 K SMC-045 Table 19 yield (799.8 MPa, **FoS = 1.2352**), RT minimum yield (1034.2 MPa, **FoS = 1.5972**), and RT ASME Level D (**margin = 1.2776**), while flagging that Service Level A/B normal primary membrane $S_m = 626.7\text{ MPa}$ is slightly exceeded (**margin = 0.9216**).
  - **3.12 MA ARC worst-case ($f_{\mathrm{halo}} = 0.40$ of $7.8\text{ MA}$):** Peak transient pin von Mises reaches **1122.36 MPa** (**FoS = 0.8375**) and an isolated 1 cm inner wall reaches **1052.74 MPa** (**FoS = 0.8929**), quantitatively reproducing Sorbom et al. (2015) Sec. 5.5.1.
- **True 3-grid time-step Roache GCI:** Newmark-$\beta$ ($\beta = 1/4, \gamma = 1/2$, $N = 200, 400, 800$) achieves observed order **$p = 2.0038$**, **$\mathrm{GCI}_{12} = 0.00199\%$**, and asymptotic range ratio **$1.00005$**.

## Verified Benchmark Table (`data/benchmark_summary.json`)
| Scenario | $I_{\mathrm{halo}}$ (MA) | $\mathrm{DAF}_{\mathrm{trans}}$ | $\sigma_1$ (MPa) | $\sigma_2$ (MPa) | $\tau_{13}$ (MPa) | von Mises (MPa) | Tresca $S_{\mathrm{int}}$ (MPa) | FoS (1030 K, 940 MPa) | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Static Pin (Nominal) | 1.80 | 1.0000 | $-270.13$ | $-185.64$ | $180.09$ | **393.17** | 412.87 | **2.3908** | PASSED |
| Static 4 cm Wall | 1.80 | 1.0000 | $-104.23$ | $-68.81$ | $9.89$ | **93.38** | 105.61 | **10.066** | PASSED |
| **Peak Transient Pin (95 Hz)** | **1.80** | **1.6469** | **$-444.88$** | **$-305.74$** | **$296.59$** | **647.52** | **679.95** | **1.4517** | **PASSED Yield (Level D)** |
| ARC Worst-Case Pin ($f_{\mathrm{halo}}=0.40$) | 3.12 | 1.6469 | $-771.13$ | $-529.95$ | $514.09$ | **1122.36** | 1178.58 | **0.8375** | FAILS 1030 K Yield |
| ARC Worst-Case 1 cm Inner Wall | 3.12 | 1.6469 | $-1190.13$ | $-785.61$ | $56.45$ | **1052.74** | 1192.81 | **0.8929** | FAILS 1030 K Yield |

## Publication Figures
![Figure 1: SDOF Transient Amplification, Pin Stress Margins, and Isotropic vs. 2D Tsai-Wu Envelopes](figures/figure1_vector.svg)

## Reproduction & Verification
```bash
pip install -r requirements.txt
pip install -e . --no-deps            # editable install of the src/ package (pyproject.toml)
python -m src.constants_loader        # shared-constants schema v2.1.0 compliance report
python -m pytest -v                   # 26/26 automated unit & peer-benchmark tests
python3 src/solver.py                 # Regenerate sweep CSV & benchmark summary JSON
python3 scripts/generate_figures.py   # Regenerate deterministic 300-DPI PNG & vector SVG
pip install weasyprint                # Optional PDF build dependency
python3 scripts/build_docs.py         # Rebuild docs/*.pdf deliverables
```

## Artifact Inventory
- `src/utils.py` — Literature-verified Inconel 718 properties (SMC-045, Sorbom 2015), isotropic von Mises / Tresca / ASME Section III margins, and comparative 2D plane-stress Tsai-Wu functions.
- `src/solver.py` — First-principles EM halo load, Timoshenko thin-shell, 18-sector shear-key pin, SDOF modal & `solve_ivp` transient ODE solver, and 3-grid Newmark-$\beta$ Roache GCI study.
- `data/raw_simulation_data.csv` — 31-point (50–200 Hz) physics-derived transient sweep (no hard-coded GCI or $T_{00}$ columns).
- `data/benchmark_summary.json` — Verified v3.0.1 benchmark summary including 1.8 MA nominal, 3.12 MA ARC worst-case, and 3-grid Roache GCI.
- `data/peer_benchmarks.json` — Verified peer-reviewed reference values with DOIs/URLs (Sorbom 2015, Riemer & Sayer 1996, SMC-045, Brooks 2023, Martinez 2014, Cocilovo & Fresa 2020).
- `figures/figure1_vector.svg` — Deterministic vector publication figure built exclusively by `scripts/generate_figures.py`.
- `tests/` — 26 automated tests covering EM/shell/pin physics, SDOF ODEs, 3-grid Roache GCI, isotropic/ASME invariants, peer benchmarks, shared constants, and figure decoupling.

## References
1. Hender, T. C., et al. (2007). *Nuclear Fusion*, 47(6), S128–S202. doi:10.1088/0029-5515/47/6/S03
2. Eidietis, N. W., et al. (2015). *Nuclear Fusion*, 55(6), 063030. doi:10.1088/0029-5515/55/6/063030
3. Sorbom, B. N., et al. (2015). *Fusion Engineering and Design*, 100, 378–405. doi:10.1016/j.fusengdes.2015.07.008
4. Special Metals Corporation (2007). *INCONEL alloy 718 (UNS N07718)*, Pub. No. SMC-045.
5. Riemer, B. W., & Sayer, R. O. (1996). *Fusion Technology*, 30(3P2A), 1016–1020. doi:10.13182/FST96-A11963070
6. Tsai, S. W., & Wu, E. M. (1971). *Journal of Composite Materials*, 5(1), 58–80. doi:10.1177/002199837100500106
7. Roache, P. J. (1994). *ASME J. Fluids Eng.*, 116(3), 405–413. doi:10.1115/1.2910291
