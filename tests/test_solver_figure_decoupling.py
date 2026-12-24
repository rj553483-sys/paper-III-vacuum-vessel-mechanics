"""Verify the solver's default entry point never mutates committed figures/*_vector.svg.

scripts/generate_figures.py is the single deterministic builder of the committed
vector figures. Running `python -m src.solver` or `python src/solver.py` must leave
every committed figures/*.svg byte-for-byte unchanged.
"""

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "figures"


def _svg_hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(FIG_DIR.glob("*.svg"))}


def _restore_tracked_outputs():
    """Put back any tracked data/figure files the solver run rewrote (test hygiene)."""
    if shutil.which("git") and (ROOT / ".git").exists():
        subprocess.run(["git", "checkout", "--", "data", "figures"], cwd=ROOT,
                       check=False, capture_output=True)


def test_committed_vector_figures_exist():
    assert _svg_hashes(), "no committed figures/*.svg found"


SOLVER_COMMANDS = [
    [sys.executable, "-m", "src.solver"],
    [sys.executable, "src/solver.py"],
]


def test_solver_default_entry_point_does_not_modify_committed_figures():
    before = _svg_hashes()
    try:
        for cmd in SOLVER_COMMANDS:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            assert proc.returncode == 0, f"{' '.join(cmd)} failed:\n{proc.stdout}\n{proc.stderr}"
            after = _svg_hashes()
            assert after == before, (
                f"{' '.join(cmd)} modified committed vector figures: "
                f"{[k for k in before if before[k] != after.get(k)]}"
            )
    finally:
        _restore_tracked_outputs()


def test_solver_refuses_to_write_figures_into_committed_figures_dir():
    before = _svg_hashes()
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "src.solver", "--write-figures", "--figure-dir", str(FIG_DIR)],
            cwd=ROOT, capture_output=True, text=True,
        )
        assert proc.returncode != 0, "--figure-dir figures/ should be refused"
        assert "refusing to write into committed figures/" in proc.stderr
        assert _svg_hashes() == before
    finally:
        _restore_tracked_outputs()


def test_solver_opt_in_diagnostic_figures_go_to_scratch_dir(tmp_path):
    before = _svg_hashes()
    scratch = tmp_path / "solver_figures"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "src.solver", "--write-figures", "--figure-dir", str(scratch)],
            cwd=ROOT, capture_output=True, text=True,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert list(scratch.glob("*.svg")), "opt-in diagnostic plot was not written to scratch dir"
        assert _svg_hashes() == before
    finally:
        _restore_tracked_outputs()
        shutil.rmtree(ROOT / "scratch", ignore_errors=True)
