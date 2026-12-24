"""
Shared physical constants loader and cross-repository consistency validator.

Loads the canonical, versioned reference data/shared_physical_constants.json
(schema v2.1.0), validates its schema and required SI keys, and checks that this
repository's own solver parameters agree with the shared reference.

Design principles
-----------------
* Read-only: this module never modifies solver state, outputs, or the shared file.
* Explicit separation between implemented design-point values and literature
  reference values (e.g. implemented ARC-class a = 1.10 m vs. published ARC
  a = 1.13 m, Sorbom et al. 2015).
* Standard library only (json, hashlib, pathlib), so the check runs in CI
  without extra dependencies.

Usage::

    python -m src.constants_loader        # prints a compliance report; exit 1 on drift
    python -m pytest -v                   # tests/test_shared_constants.py runs the same checks
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
SHARED_CONSTANTS_PATH = REPO_ROOT / "data" / "shared_physical_constants.json"

EXPECTED_SCHEMA_VERSION = "v2.1.0"
EXPECTED_SCHEMA_NAME = "shared_physical_constants"

# SHA-256 of the canonical byte-identical mirror (schema v2.1.0) committed in all six
# fusion repositories. A mismatch means this copy drifted from the canonical file.
CANONICAL_SHA256 = "2e3ad1a09da92efa01712ce1b24ecf34c96b6448867d60fb4319528abfe60aec"

REQUIRED_TOP_LEVEL_KEYS = (
    "schema_version",
    "schema_name",
    "si_constants",
    "unit_conversions",
    "pb17li_martelli_2019",
    "rebco",
    "arc_reference_geometry",
    "structural_inconel_718_MPa",
)

# Required SI constants and their expected units (dimensional guard).
REQUIRED_SI_KEYS: Dict[str, str] = {
    "vacuum_permeability_mu0": "H/m",
    "vacuum_permittivity_eps0": "F/m",
    "speed_of_light_c": "m/s",
    "elementary_charge_e": "C",
    "boltzmann_constant_kB": "J/K",
    "standard_gravity_g0": "m/s^2",
}


class SharedConstantsError(AssertionError):
    """Raised when the shared constants file or a solver parameter fails validation."""


def load_shared_constants(path=SHARED_CONSTANTS_PATH) -> Dict[str, Any]:
    """Load and return the shared constants JSON."""
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def file_sha256(path=SHARED_CONSTANTS_PATH) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_schema(data: Dict[str, Any]) -> List[str]:
    """Validate schema version, name, required top-level keys and SI keys/units."""
    errors: List[str] = []
    if data.get("schema_version") != EXPECTED_SCHEMA_VERSION:
        errors.append(
            "schema_version is %r, expected %r" % (data.get("schema_version"), EXPECTED_SCHEMA_VERSION)
        )
    if data.get("schema_name") != EXPECTED_SCHEMA_NAME:
        errors.append("schema_name is %r, expected %r" % (data.get("schema_name"), EXPECTED_SCHEMA_NAME))
    for key in REQUIRED_TOP_LEVEL_KEYS:
        if key not in data:
            errors.append("missing top-level key: " + key)
    si = data.get("si_constants", {})
    for key, unit in REQUIRED_SI_KEYS.items():
        if key not in si:
            errors.append("missing SI constant: " + key)
            continue
        entry = si[key]
        if not isinstance(entry, dict) or "value" not in entry:
            errors.append("SI constant %s has no numeric 'value'" % key)
            continue
        if not isinstance(entry["value"], (int, float)):
            errors.append("SI constant %s value is not numeric" % key)
        if entry.get("unit") != unit:
            errors.append("SI constant %s unit is %r, expected %r" % (key, entry.get("unit"), unit))
    # Internal consistency: mu0 is the conventional 4*pi*1e-7 used by the solvers.
    mu0_entry = si.get("vacuum_permeability_mu0")
    if isinstance(mu0_entry, dict) and isinstance(mu0_entry.get("value"), (int, float)):
        if not math.isclose(mu0_entry["value"], 4.0 * math.pi * 1e-7, rel_tol=1e-15):
            errors.append("vacuum_permeability_mu0 differs from 4*pi*1e-7")
    # Unit-conversion dimensional guards.
    uc = data.get("unit_conversions", {})
    expected_uc = {"uohm_cm2_to_ohm_m2": 1e-10, "MPa_to_Pa": 1e6, "MJ_to_J": 1e6, "um_to_m": 1e-6}
    for key, val in expected_uc.items():
        if key not in uc:
            errors.append("missing unit conversion: " + key)
        elif not math.isclose(float(uc[key]["value"]), val, rel_tol=1e-15):
            errors.append("unit conversion %s = %s, expected %s" % (key, uc[key]["value"], val))
    return errors


def _check(label: str, implemented: Any, shared: Any, kind: str, rel_tol: float = 1e-12) -> Dict[str, Any]:
    if isinstance(implemented, (list, tuple)) or isinstance(shared, (list, tuple)):
        a_list, b_list = list(implemented), list(shared)
        ok = len(a_list) == len(b_list) and all(
            math.isclose(float(a), float(b), rel_tol=rel_tol, abs_tol=0.0) for a, b in zip(a_list, b_list)
        )
    elif isinstance(implemented, (int, float)) and isinstance(shared, (int, float)) \
            and not isinstance(implemented, bool):
        ok = math.isclose(float(implemented), float(shared), rel_tol=rel_tol, abs_tol=0.0)
    else:
        ok = implemented == shared
    return {"parameter": label, "implemented": implemented, "shared": shared, "category": kind, "match": bool(ok)}


def design_point_literature_separation(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return the explicit implemented-vs-literature ARC geometry separation."""
    arc = data["arc_reference_geometry"]
    impl = arc["implemented_design_point"]
    return {
        "implemented_design_point": {k: impl[k] for k in ("R0_m", "a_m", "B0_T", "kappa", "B_peak_T")},
        "published_arc_minor_radius_a_m": arc["published_arc_minor_radius_a_m"],
        "published_arc_source": arc["published_arc_source"],
        "note": (
            "Implemented design point a = %.2f m is kept distinct from the published ARC "
            "minor radius a = %.2f m; the shared file records both without altering solver outputs."
            % (impl["a_m"], arc["published_arc_minor_radius_a_m"])
        ),
    }


# REPO_SPECIFIC_CHECKS is defined below (per repository).

REPOSITORY_NAME = "paper-III-vacuum-vessel-mechanics"


def solver_parameter_checks(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Compare Paper III (Inconel 718 Tsai-Wu) solver parameters with the shared reference."""
    from . import utils as u

    shared = data["structural_inconel_718_MPa"]
    checks = []
    for key in ("X_T", "X_C", "Y_T", "Y_C", "S_13"):
        checks.append(_check("INCONEL_718_PROPS[%s] [MPa]" % key, u.INCONEL_718_PROPS[key],
                             shared[key], "implemented design point"))
    checks.append(_check("structural_inconel_718_MPa.used_by", REPOSITORY_NAME,
                         shared.get("used_by"), "provenance"))
    return checks


def build_report() -> Dict[str, Any]:
    data = load_shared_constants()
    schema_errors = validate_schema(data)
    sha = file_sha256()
    checks = solver_parameter_checks(data)
    sep = design_point_literature_separation(data)
    ok = (
        not schema_errors
        and sha == CANONICAL_SHA256
        and all(c["match"] for c in checks)
        and math.isclose(sep["implemented_design_point"]["a_m"], 1.10, rel_tol=1e-12)
        and math.isclose(sep["published_arc_minor_radius_a_m"], 1.13, rel_tol=1e-12)
        and sep["implemented_design_point"]["a_m"] != sep["published_arc_minor_radius_a_m"]
    )
    return {
        "repository": REPOSITORY_NAME,
        "schema_version": data.get("schema_version"),
        "sha256": sha,
        "byte_identical_to_canonical": sha == CANONICAL_SHA256,
        "schema_errors": schema_errors,
        "solver_parameter_checks": checks,
        "design_point_vs_literature": sep,
        "status": "PASS" if ok else "FAIL",
    }


def validate_or_raise() -> Dict[str, Any]:
    report = build_report()
    if report["status"] != "PASS":
        raise SharedConstantsError(json.dumps(report, indent=2, default=str))
    return report


def main() -> int:
    report = build_report()
    print("Shared constants compliance: %s (schema %s, sha256 %s)" % (
        report["repository"], report["schema_version"], report["sha256"][:12]))
    for err in report["schema_errors"]:
        print("  SCHEMA ERROR:", err)
    for c in report["solver_parameter_checks"]:
        print("  [%s] %-58s implemented=%s shared=%s" % (
            "OK" if c["match"] else "DRIFT", c["parameter"], c["implemented"], c["shared"]))
    sep = report["design_point_vs_literature"]
    print("  Design point a = %.2f m (implemented) vs published ARC a = %.2f m (literature)" % (
        sep["implemented_design_point"]["a_m"], sep["published_arc_minor_radius_a_m"]))
    print("STATUS:", report["status"])
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
