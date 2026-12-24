# Changelog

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
