"""Shared physical constants (schema v2.1.0) compliance tests."""

import json

import pytest

from src.constants_loader import (
    CANONICAL_SHA256,
    EXPECTED_SCHEMA_VERSION,
    REQUIRED_SI_KEYS,
    SHARED_CONSTANTS_PATH,
    build_report,
    design_point_literature_separation,
    file_sha256,
    load_shared_constants,
    solver_parameter_checks,
    validate_schema,
)


def test_shared_constants_schema_version_and_required_si_keys():
    data = load_shared_constants()
    assert data["schema_version"] == EXPECTED_SCHEMA_VERSION == "v2.1.0"
    for key in REQUIRED_SI_KEYS:
        assert key in data["si_constants"]
        assert "unit" in data["si_constants"][key]
    assert validate_schema(data) == []


def test_shared_constants_file_is_byte_identical_to_canonical_mirror():
    assert SHARED_CONSTANTS_PATH.exists()
    assert file_sha256() == CANONICAL_SHA256


def test_solver_parameters_match_shared_constants():
    data = load_shared_constants()
    checks = solver_parameter_checks(data)
    assert checks, "no solver parameter checks defined"
    drift = [c for c in checks if not c["match"]]
    assert not drift, json.dumps(drift, indent=2, default=str)


def test_implemented_design_point_separated_from_literature_reference():
    sep = design_point_literature_separation(load_shared_constants())
    assert sep["implemented_design_point"]["a_m"] == pytest.approx(1.10)
    assert sep["published_arc_minor_radius_a_m"] == pytest.approx(1.13)
    assert sep["implemented_design_point"]["a_m"] != sep["published_arc_minor_radius_a_m"]


def test_shared_constants_compliance_report_passes():
    assert build_report()["status"] == "PASS"
