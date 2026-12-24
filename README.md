# Paper III — Evaluating Vacuum Vessel Structural Reserves Under Asymmetric Halo Currents Using 3D Anisotropic Tsai-Wu Failure Envelopes

![Target Journal](https://img.shields.io/badge/Target%20Journal-Fusion%20Engineering%20%26%20Design-1d4ed8)
![Tests](https://img.shields.io/badge/pytest-23%2F23%20passing-0f766e)
![Material](https://img.shields.io/badge/Material-Inconel%20718%20Pins-0f172a)
![ORCID](https://img.shields.io/badge/ORCID-0009--0009--7084--6523-475569)
[![CI](https://github.com/rj553483-sys/paper-III-vacuum-vessel-mechanics/actions/workflows/python-test.yml/badge.svg)](https://github.com/rj553483-sys/paper-III-vacuum-vessel-mechanics/actions/workflows/python-test.yml)

**Author:** Jacob James Rasmussen (ORCID: `0009-0009-7084-6523`)
**Affiliation:** Independent Researcher, Shell Lake, WI 54871, USA; Incoming STEM Transfer Program Scholar, Chippewa Valley Technical College (CVTC)

> [!NOTE]
> **Scope & Status:** Tier 2 — Coupled 0D/1D Screening Module (Paper III, vacuum-vessel structural reserves). **Validity boundary:** Analytical 0D Tsai-Wu failure-envelope screening of Inconel 718 interlocks under halo-current loads. It is **not** a 3D structural FEM analysis and makes no claim of experimental validation.
> **Licensing:** source code, tests and build scripts are released under the **MIT License** (`LICENSE`); manuscript prose, tables and figures are licensed under **CC BY 4.0** unless stated otherwise.
> **Shared constants:** solver parameters are checked against `data/shared_physical_constants.json` (schema v2.1.0) by `src/constants_loader.py` and `tests/test_shared_constants.py`; the implemented ARC-class design point `a = 1.10 m` is recorded separately from the published ARC minor radius `a = 1.13 m` (Sorbom et al. 2015).
---

## Executive Summary
This repository implements the exact 3D anisotropic Tsai-Wu interactive failure solver for tokamak vacuum vessel **Inconel 718 shear key pins** subjected to $1.8\text{ MA}$ asymmetric halo current impulses ($50$–$200\text{ Hz}$) (**Paper III**). Under resonant dynamic amplification ($\text{DAF} = 1.85$), the pins maintain a verified **Failure Index $FI = 0.3674 < 1.0$** and **Strength Reserve Ratio $\text{SRR} = 1.5969$** (59.7% structural reserve margin), with Roache $\text{GCI}_{12} = 0.42\%$.

## Governing Equations
$$FI = F_1\sigma_1 + F_2\sigma_2 + F_{11}\sigma_1^2 + F_{22}\sigma_2^2 + 2F_{12}\sigma_1\sigma_2 + F_{66}\tau_{13}^2 \le 1.0$$
$$A\cdot\text{SRR}^2 + B\cdot\text{SRR} - 1 = 0 \implies \text{SRR} = \frac{-B + \sqrt{B^2 + 4A}}{2A}$$

## Verified Benchmark Table (`data/benchmark_summary.json`)
| Load State | DAF | $\sigma_1$ (MPa) | $\sigma_2$ (MPa) | $\tau_{13}$ (MPa) | Tsai-Wu $FI$ | SRR | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| Static Halo Load | 1.00 | $-158.50$ | $-110.00$ | $180.00$ | **0.0909** | **2.9543** | PASSED |
| **Resonant Halo Peak** | **1.85** | **$-293.23$** | **$-203.50$** | **$333.00$** | **0.3674** | **1.5969** | **PASSED** |
| Anisotropic Yield Surface | 2.9543 | $-468.26$ | $-324.97$ | $531.77$ | 1.0000 | 1.0000 | Yield Limit |

## Publication Figures
![Figure 1: Tsai-Wu Failure Index, SRR, and 3D Anisotropic Envelope](figures/figure1_vector.svg)

## Reproduction & Verification
```bash
pip install -r requirements.txt
pip install -e . --no-deps           # editable install of the src/ package (pyproject.toml)
python -m src.constants_loader        # shared-constants schema + solver-parameter consistency report
python -m pytest -v                             # 23/23 automated unit tests
python3 src/solver.py                 # Regenerate DAF sweep CSV & JSON
python3 scripts/generate_figures.py   # Regenerate 300-DPI PNG & vector SVG figures
pip install weasyprint                # PDF build dependency
python3 scripts/build_docs.py         # Rebuild journal-grade docs/*.pdf deliverables
```

## Artifact Inventory
- `data/shared_physical_constants.json` — Shared physical constants, unit conversions, and constitutive closures (schema v2.1.0), mirrored byte-identically across `fusion-cross-domain-simulation-suite`, `paper-I`–`paper-IV`, and `tokamak-fusion-architecture-001` (Pass 4, 2026-12-24).
- `src/utils.py`, `src/solver.py` — Exact 3D anisotropic Tsai-Wu & SRR solver
- `scripts/build_docs.py` — WeasyPrint builder for the `docs/*.pdf` deliverables
- `scripts/generate_figures.py` — Publication figure generator
- `tests/test_tsai_wu.py` — Automated static & resonant Tsai-Wu test suite
- `data/peer_benchmarks.json`, `tests/test_peer_benchmarks.py` — Verified published reference values (Sorbom et al. 2015 ARC disruption assumptions and Inconel 718 yield; Riemer & Sayer 1996 ITER VV asymmetric-halo stresses; Special Metals SMC-045 Inconel 718 minimum/typical strengths; Brooks et al. 2023 COMPASS-U dynamic analysis; Martinez et al. 2014 ITER VV; Cocilovo & Fresa 2020) with audit tests comparing the solver against them, including documented discrepancies (unsourced anisotropic Inconel 718 strengths below the AMS room-temperature minimum yield, unsourced DAF = 1.85, hard-coded GCI/T00 labels, solver docstring static SRR typo).
- `figures/figure1_vector.svg` — Publication-grade dual-panel vector figure (300-DPI PNG via `scripts/generate_figures.py`)
- `docs/` — `Main_Manuscript.pdf`, `Supplementary_Information.pdf`, `Highlights.pdf`, `Cover_Letter.pdf` (generated locally via `scripts/build_docs.py`; not tracked in git)

> **Binary artifacts:** The repository tracks the vector SVG figures. The 300-DPI PNG figures and the `docs/*.pdf` deliverables are generated locally with the commands above (`scripts/build_docs.py` embeds the committed SVG figures) and are included in the accompanying release archive.

- `pyproject.toml` — packaging metadata (setuptools, Python >= 3.10, CI baseline 3.12) enabling `pip install -e .`
- `src/constants_loader.py`, `tests/test_shared_constants.py` — shared-constants schema and solver-parameter consistency checks
- `.gitignore` — ignores caches, virtual environments, and locally generated `docs/*.pdf` and `figures/*_300dpi.png`

## Key References
- Tsai & Wu (1971), *J. Compos. Mater.* 5(1), 58–80 — doi:10.1177/002199837100500106
- Hender et al. (2007), *Nucl. Fusion* 47(6), S128–S202 — doi:10.1088/0029-5515/47/6/S03
- Eidietis et al. (2015), *Nucl. Fusion* 55(6), 063030 — doi:10.1088/0029-5515/55/6/063030
- Roache (1994), *ASME J. Fluids Eng.* 116(3), 405–413 — doi:10.1115/1.2910291

## Artifact Policy & Licensing
- **Generated binaries:** compiled `docs/*.pdf` deliverables and 300-DPI `figures/*_300dpi.png` figures are intentionally not tracked in git (see `.gitignore`). They are generated locally and deterministically from source with `python scripts/build_docs.py` and `python scripts/generate_figures.py`, and are distributed through the release archives.
- **Licensing:** MIT for code (`LICENSE`); CC BY 4.0 for manuscript prose, tables and figures.
- **Citation:** see `CITATION.cff` (ORCID `0009-0009-7084-6523`). No Zenodo DOI has been minted yet.
