"""Test license inventory parsing and strict package coverage.

The audit must match the locked runtime dependency set exactly.
"""

import json

import pytest
from scripts.ci.check_licenses import (
    parse_exported_requirements,
    validate_license_inventory,
)

pytestmark = pytest.mark.unit


def test_runtime_requirement_export_yields_normalized_package_names() -> None:
    """Parse locked requirement names and ignore comments and options.

    Name normalization follows Python package metadata conventions.
    """
    requirements = (
        "# Generated lock export\n"
        "AnyIO==4.16.0\n"
        "-e .\n"
        "Titanspan==0.1.0 ; python_version >= '3.12'\n"
    )

    assert parse_exported_requirements(requirements) == {
        "anyio",
        "titanspan",
    }


def test_license_inventory_accepts_current_runtime_dependency_licenses() -> (
    None
):
    """Accept reviewed license metadata for the current dependency set.

    The rows include direct framework dependencies and their transitive
    runtime packages.
    """
    payload = json.dumps(
        [
            {"Name": "Dishka", "License": "Apache-2.0"},
            {"Name": "FastAPI", "License": "MIT"},
            {"Name": "Pydantic Settings", "License": "MIT"},
            {"Name": "Starlette", "License": "BSD-3-Clause"},
            {"Name": "typing-extensions", "License": "PSF-2.0"},
        ]
    )

    rows, errors = validate_license_inventory(
        payload,
        expected_packages={
            "dishka",
            "fastapi",
            "pydantic-settings",
            "starlette",
            "typing-extensions",
        },
    )

    assert rows == [
        ("dishka", "Apache-2.0"),
        ("fastapi", "MIT"),
        ("pydantic-settings", "MIT"),
        ("starlette", "BSD-3-Clause"),
        ("typing-extensions", "PSF-2.0"),
    ]
    assert errors == []


def test_license_inventory_rejects_missing_unknown_and_unexpected_records() -> (
    None
):
    """Fail closed for missing metadata and packages outside the lock set.

    Every reported dependency must have an expected and reviewed license.
    """
    payload = json.dumps(
        [
            {"Name": "FastAPI", "License": "Unknown"},
            {"Name": "unlisted", "License": "Proprietary"},
        ]
    )

    _, errors = validate_license_inventory(
        payload,
        expected_packages={"fastapi", "missing"},
    )

    assert "missing package license metadata: missing" in errors
    assert "unknown license metadata for fastapi" in errors
    assert any("unexpected package" in error for error in errors)


def test_license_inventory_rejects_unreviewed_license_identifiers() -> None:
    """Require explicit review before accepting a new license identifier.

    Unrecognized license names cannot silently enter the runtime inventory.
    """
    payload = json.dumps([{"Name": "FastAPI", "License": "Proprietary"}])

    _, errors = validate_license_inventory(
        payload,
        expected_packages={"fastapi"},
    )

    assert errors == ["unreviewed license for fastapi: Proprietary"]


@pytest.mark.parametrize("payload", ["[]"])
def test_license_inventory_rejects_missing_runtime_rows(payload: str) -> None:
    """Require one license record for each locked runtime package.

    Args:
        payload: JSON license inventory to validate.
    """
    _, errors = validate_license_inventory(
        payload,
        expected_packages={"fastapi"},
    )

    assert errors == ["missing package license metadata: fastapi"]


def test_license_inventory_rejects_malformed_report() -> None:
    """Report malformed license JSON without trusting its contents.

    The validator returns a diagnostic instead of accepting partial data.
    """
    rows, errors = validate_license_inventory(
        "{invalid",
        expected_packages={"fastapi"},
    )

    assert rows == []
    assert len(errors) == 1
    assert errors[0].startswith("license report contains invalid JSON:")


def test_ai_license_review_is_specific_to_distribution() -> None:
    """Review reciprocal terms only for the expected AI distribution.

    The same license from an unrelated package requires separate review.
    """
    rows, errors = validate_license_inventory(
        json.dumps(
            [
                {"Name": "psycopg", "License": "LGPL-3.0-only"},
                {"Name": "other", "License": "LGPL-3.0-only"},
            ]
        ),
        expected_packages={"psycopg", "other"},
    )
    assert ("psycopg", "LGPL-3.0-only") in rows
    assert errors == ["unreviewed license for other: LGPL-3.0-only"]


def test_unknown_ai_license_requires_matching_wheel_evidence() -> None:
    """Reject an unknown license when the reported file differs.

    The audited wheel name and version alone cannot authorize metadata.
    """
    _, errors = validate_license_inventory(
        json.dumps(
            [
                {
                    "Name": "taskiq-dependencies",
                    "Version": "1.5.7",
                    "License": "UNKNOWN",
                    "LicenseText": "A different license file",
                }
            ]
        ),
        expected_packages={"taskiq-dependencies"},
    )
    assert errors == ["unknown license metadata for taskiq-dependencies"]
