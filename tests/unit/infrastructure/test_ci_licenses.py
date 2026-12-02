"""Test license inventory parsing and strict package coverage.

The audit must match the locked runtime dependency set exactly.
"""

import json
from importlib.metadata import distribution, metadata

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
        "Titancore==0.1.0 ; python_version >= '3.12'\n"
    )

    assert parse_exported_requirements(requirements) == {
        "anyio",
        "titancore",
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
            {"Name": "greenlet", "License": "MIT AND PSF-2.0"},
            {"Name": "PyYAML", "License": "MIT License"},
            {"Name": "Starlette", "License": "BSD-3-Clause"},
            {"Name": "typing-extensions", "License": "PSF-2.0"},
        ]
    )

    rows, errors = validate_license_inventory(
        payload,
        expected_packages={
            "dishka",
            "fastapi",
            "greenlet",
            "pyyaml",
            "starlette",
            "typing-extensions",
        },
    )

    assert rows == [
        ("dishka", "Apache-2.0"),
        ("fastapi", "MIT"),
        ("greenlet", "MIT AND PSF-2.0"),
        ("pyyaml", "MIT License"),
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


def test_reviewed_full_license_text_is_exact_and_package_scoped() -> None:
    """Accept the reviewed tokenizer license without accepting modified text.

    Package metadata sometimes embeds the full license instead of its name.
    """
    text = metadata("tiktoken")["License"]
    assert isinstance(text, str)
    payload = json.dumps([{"Name": "tiktoken", "License": text}])
    rows, errors = validate_license_inventory(
        payload, expected_packages={"tiktoken"}
    )
    assert rows == [("tiktoken", "MIT")]
    assert errors == []
    for name, license_text in [
        ("tiktoken", text + "\nAdditional restrictions apply."),
        ("unreviewed-package", text),
    ]:
        payload = json.dumps([{"Name": name, "License": license_text}])
        _rows, errors = validate_license_inventory(
            payload, expected_packages={name}
        )
        assert any("unreviewed license" in error for error in errors)


def test_rank_bm25_license_alias_is_package_scoped() -> None:
    """Accept the reviewed upstream Apache spelling only for its distribution.

    Unknown package claims and changed metadata still fail closed.
    """
    payload = '[{"Name": "rank-bm25", "License": "Apache2.0"}]'
    rows, errors = validate_license_inventory(
        payload, expected_packages={"rank-bm25"}
    )
    assert errors == []
    assert rows == [("rank-bm25", "Apache-2.0")]
    _rows, other_errors = validate_license_inventory(
        '[{"Name": "unreviewed", "License": "Apache2.0"}]',
        expected_packages={"unreviewed"},
    )
    assert any("unreviewed license" in error for error in other_errors)


@pytest.mark.parametrize(
    ("package", "filename"),
    [
        ("taskiq-redis", "licenses/LICENSE"),
        ("taskiq-dependencies", "LICENSE"),
    ],
)
def test_reviewed_shipped_license_text(package: str, filename: str) -> None:
    """Accept exact reviewed license files when package metadata is unknown.

    Args:
        package: Distribution with incomplete license-name metadata.
        filename: Shipped MIT license file relative to its metadata directory.
    """
    text = distribution(package).read_text(filename)
    assert isinstance(text, str)
    payload = json.dumps(
        [{"Name": package, "License": "UNKNOWN", "LicenseText": text}]
    )
    rows, errors = validate_license_inventory(
        payload, expected_packages={package}
    )
    assert rows == [(package, "MIT")]
    assert errors == []
    for name, license_text in [
        ("unreviewed-package", text),
        (package, text + "modified"),
    ]:
        _rows, errors = validate_license_inventory(
            json.dumps(
                [
                    {
                        "Name": name,
                        "License": "UNKNOWN",
                        "LicenseText": license_text,
                    }
                ]
            ),
            expected_packages={name},
        )
        assert any("unknown license" in error for error in errors)
