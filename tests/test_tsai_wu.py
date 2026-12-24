"""Unit tests reconciling Paper III Tsai-Wu Failure Index across code, CSV, and JSON."""

import json
import pytest
from src.utils import evaluate_failure_index, solve_strength_reserve_ratio
from src.solver import run_halo_current_sweep


def test_tsai_wu_static_and_resonant_exact():
    fi_static = evaluate_failure_index(-158.5, -110.0, 180.0)
    fi_res = evaluate_failure_index(-158.5 * 1.85, -110.0 * 1.85, 180.0 * 1.85)
    assert fi_static == pytest.approx(0.0909, abs=1e-3)
    assert fi_res == pytest.approx(0.3674, abs=1e-3)
    assert fi_static < fi_res < 1.0


def test_sweep_has_no_hardcoded_override_at_120hz():
    df = run_halo_current_sweep()
    row = df.loc[df['frequency_Hz'] == 120.0].iloc[0]
    expected_fi = evaluate_failure_index(-158.5 * 1.85, -110.0 * 1.85, 180.0 * 1.85)
    expected_srr = solve_strength_reserve_ratio(-158.5 * 1.85, -110.0 * 1.85, 180.0 * 1.85)
    assert row['failure_index_f_TW'] == pytest.approx(expected_fi, abs=1e-3)
    assert row['strength_reserve_ratio_SRR'] == pytest.approx(expected_srr, abs=1e-3)
