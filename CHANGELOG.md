# Changelog

## [3.0.0] — 2026-12-24 (First-Principles Physics & Verification Remediation)
### Replaced Hard-Coded Inputs & Prescribed Models with First-Principles Mechanics
- **EM Disruption Loads -> Thin-Shell & Pin Stresses (`src/solver.py`):** Replaced the hard-coded stress tuple `(-158.5, -110.0, 180.0) MPa` with Lorentz pressure `p_EM = TPF*I_halo*B0/(2*pi*R0)` and n=1 lateral force `F_lat = 0.5*(TPF-1)*I_halo*B0*(2*a)` driving Timoshenko clamped thin-shell vessel stresses and 18-sector shear-key pin bending, bearing, and Jourawski circular-section shear stresses.
- **Genuine SDOF Modal & Transient ODE Solver (`src/solver.py`):** Replaced the prescribed Gaussian `DAF(f) = 1 + 0.85*exp(-((f-120)/25)^2)` with derived vessel mass (`m_eff = 24,113.8 kg`), 18-pin stiffness (`k_eff = 2.406e10 N/m`, `f_n = 158.99 Hz`), exact steady-state harmonic transfer function `DAF_harm(f)`, and `scipy.integrate.solve_ivp` transient half-sine and exponential disruption pulse integration (`zeta = 0.05`).
- **True 3-Grid Time-Step Roache GCI (`src/solver.py`):** Removed fabricated `GCI_percent = 0.42` and `T00_positivity = PASSED` columns; implemented 3-grid Newmark-beta (`N = 200, 400, 800`) with cubic Hermite peak extraction (`p = 2.0038`, `GCI_12 = 0.00199%`, asymptotic range ratio `1.00005`).
- **Primary Isotropic Ductile Qualification (`src/utils.py`):** Added literature-verified Inconel 718 properties (Special Metals SMC-045 RT min yield `1034.2 MPa`, Table 19 1033 K `799.8 MPa`; Sorbom et al. 2015 1030 K `940 MPa`), von Mises, Tresca stress intensity, and ASME BPVC Section III `S_m` / Level D margins; retained `INCONEL_718_PROPS` solely for `shared_physical_constants.json` v2.1.0 compatibility and comparative 2D Tsai-Wu sensitivity.
- **ARC 3.12 MA Worst-Case Benchmark:** Quantitatively reproduced Sorbom et al. (2015) Sec. 5.5.1's survival warning (pin `1122.36 MPa`, 1 cm inner wall `1052.74 MPa` > `940 MPa` yield).
- **Documentation & Citation Fixes:** Removed misleading "3D anisotropic" claim, removed stale `SRR = 3.0910` docstring typo, fixed `scripts/build_docs.py` citation numbering `[1]`–`[7]`, regenerated deterministic `figures/figure1_vector.svg`, and expanded `pytest` suite to 26/26 passing tests.

## Peer-Reviewed Benchmark Fixtures — 2026-12-24

- Added `data/peer_benchmarks.json`: published reference values transcribed from primary sources with DOIs/URLs (Sorbom et al. 2015 ARC, doi:10.1016/j.fusengdes.2015.07.008; Riemer & Sayer 1996 ITER VV halo asymmetry, doi:10.13182/FST96-A11963070; Special Metals SMC-045 Inconel 718 bulletin; Brooks et al. 2023, doi:10.1080/15361055.2023.2215681; Martinez et al. 2014, doi:10.1016/j.fusengdes.2014.02.066; Cocilovo & Fresa 2020, doi:10.1016/j.fusengdes.2020.111684).
- Added `tests/test_peer_benchmarks.py` (12 tests). Discrepancy tests record audited differences as ground truth; they do not assert agreement. No solver output, data, or figure was changed.
- README test count updated from 11/11 to 23/23.

## Repository Metadata Polish - 2026-12-24

- Added live GitHub Actions CI badge to `README.md`.
- Restored the full standard MIT License text in `LICENSE` (previously truncated), so GitHub detects the license as MIT. The prose/figures licensing note remains in `README.md`.
- Synchronized `CITATION.cff` (author Jacob James Rasmussen, ORCID 0009-0009-7084-6523).
- Added `.zenodo.json` deposition metadata (used by Zenodo for any future archived release).

## Deterministic SVG Output — 2026-12-24 (Final Compliance Cleanup)

- **`scripts/generate_figures.py`**: set `matplotlib.rcParams['svg.hashsalt'] = 'paper-III-vacuum-vessel-mechanics'` so Matplotlib's internal SVG element IDs are stable across runs, and passed `metadata={"Date": None, "Creator": None}` to every `.svg` `savefig(...)` call so the generation timestamp and Matplotlib creator string are omitted.
- Regenerated the 1 committed `figures/*_vector.svg` file(s). Two consecutive runs produce byte-identical SVGs (identical SHA-256). Compared with the previous committed SVGs, the drawing content is unchanged after normalizing the Matplotlib timestamp/creator metadata and internal element IDs.
- No solver, physics, or numerical result was changed.

## Figure-Source Decoupling — 2026-12-24

### Changed
- **`src/solver.py` no longer writes figures by default.** Previously, running `python src/solver.py` / `python -m src.solver` (including the CI "Run solver verification" step) silently overwrote the committed `figures/*_vector.svg` with legacy solver-side plots of different dimensions and styling. The default solver run now only computes and writes the `data/` CSV/JSON outputs; its numerical results are unchanged.
- The legacy solver-side plotting code is retained but opt-in only: `python -m src.solver --write-figures [--figure-dir DIR]` writes diagnostic plots to a scratch directory (default `scratch/solver_figures/`, now git-ignored) and refuses to write into the committed `figures/` directory.
- **`scripts/generate_figures.py` is the single deterministic builder of the committed `figures/*_vector.svg`** (it uses the same verified physics functions in `src/utils.py` as the solver).

### Added
- **`tests/test_solver_figure_decoupling.py`**: runs `python -m src.solver` and `python src/solver.py` and asserts every committed `figures/*.svg` is byte-for-byte unchanged; also checks that `--figure-dir figures/` is refused and that opt-in diagnostic plots go only to the scratch directory.

## Compliance Pass — 2026-12-24 (GitHub Repository Compliance Checklist)

### Added
- **Scope & Status banner** near the top of `README.md` (tier classification, explicit 0D/1D screening vs. 3D FEM/CFD/MHD validity boundary, MIT code vs. CC BY 4.0 prose/figures licensing note).
- **`pyproject.toml`** (setuptools, `requires-python = ">=3.10"`, CI baseline Python 3.12, `src` package) so `pip install -e .` works without `PYTHONPATH` hacks.
- **`.gitignore`** ignoring `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.venv/`, packaging artifacts, and locally generated `docs/*.pdf` and `figures/*_300dpi.png` (rebuilt via `scripts/build_docs.py` / `scripts/generate_figures.py`; distributed through release archives).
- **`src/constants_loader.py`** and **`tests/test_shared_constants.py`**: load `data/shared_physical_constants.json`, validate schema `v2.1.0`, required SI keys/units and unit conversions, confirm the file is byte-identical to the canonical mirror (SHA-256 `2e3ad1a0…aec`), and assert this repository's solver parameters match the shared reference. Implemented design-point values (ARC-class `a = 1.10 m`) are kept explicitly separate from literature reference values (published ARC `a = 1.13 m`). No solver output was changed.

### Changed
- **CI** (`.github/workflows/python-test.yml`): `actions/checkout@v4`, `actions/setup-python@v5` (`"3.12"`), `pip install -r requirements.txt` + `pip install -e . --no-deps`, shared-constants JSON schema check, `python -m src.constants_loader`, solver run, and `python -m pytest -v`.
- **README**: reproduction commands use `python -m pytest -v`; test count updated from 2/2 to 7/7 (adds 5 shared-constants compliance tests); added Artifact Policy & Licensing section.

## v2.0.0 — 2026-12-23 (Lab-Standard Publication Figures, Typeset PDFs & README Upgrade)

### Upgraded
- Added reproducible `scripts/generate_figures.py` generating 300-DPI PNG and crisp vector SVG publication figures directly from the fixed solvers.
- Rebuilt all `docs/*.pdf` manuscripts and technical artifacts via WeasyPrint with journal-grade typesetting, formatted equations, verified benchmark tables, embedded figures, physical discussions, and peer-reviewed DOIs (exported in release archive).
- Upgraded `README.md` to national-lab standard with badges, governing equations, verified benchmark tables, embedded vector figure previews, and exact reproduction commands.

## v2.0.0 — 2026-12-23 (Tsai-Wu Failure Index Reconciliation)

### Fixed
- **Removed Hardcoded `0.244` Override:** Removed `if abs(f - 120.0) < 1.0: f_tw, srr = 0.244, 1.61` from `src/solver.py`.
- **Reconciled Code, Data, & Docs:** `src/utils.py`, `src/solver.py`, `data/raw_simulation_data.csv`, `data/benchmark_summary.json`, and `README.md` now agree identically: static nominal ($\text{DAF}=1.00$) yields $FI = 0.0909$ ($\text{SRR}=3.09$) and resonant peak ($f=120\text{ Hz}, \text{DAF}=1.85$) yields $FI = 0.3674$ ($\text{SRR}=1.60$).

### Added
- Unit test suite `tests/test_tsai_wu.py`.
