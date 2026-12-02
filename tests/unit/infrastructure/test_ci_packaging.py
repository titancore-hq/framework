"""Test Python distribution contents and agent-file exclusions.

The package audit treats wheel and source distribution contents as
independent deliverables with different required files.
"""

import pytest
from scripts.ci.check_distributions import validate_sdist, validate_wheel

pytestmark = pytest.mark.unit


def test_wheel_contains_metadata_typing_and_license() -> None:
    """Accept a typed wheel with installable metadata and no dev assets.

    The wheel must include the runtime typing marker and preserve metadata
    needed for installation and licensing.
    """
    members = [
        "titancore/__init__.py",
        "titancore/py.typed",
        "titancore-1.2.3.dist-info/METADATA",
        "titancore-1.2.3.dist-info/licenses/LICENSE",
        "titancore-1.2.3.dist-info/licenses/THIRD_PARTY_NOTICES.md",
    ]
    metadata = "Name: titancore\nVersion: 1.2.3\nRequires-Python: >=3.12\n"

    assert validate_wheel(members, metadata) == []


def test_wheel_rejects_missing_runtime_contracts_and_agent_files() -> None:
    """Report missing package files and development-only instructions.

    Repository guidance must remain outside the installed runtime package.
    """
    errors = validate_wheel(
        [
            "titancore/__init__.py",
            "titancore/AGENTS.md",
            "titancore-1.2.3.dist-info/METADATA",
        ],
        "Name: titancore\nVersion: 1.2.3\n",
    )

    assert any("py.typed" in error for error in errors)
    assert any("AGENTS.md" in error for error in errors)
    assert any("Python 3.12 or later" in error for error in errors)


def test_wheel_rejects_obsolete_entry_points() -> None:
    """Reject removed feature entry points in the installed package.

    The retained foundation exposes its API through normal Python imports.
    """
    errors = validate_wheel(
        [
            "titancore/__init__.py",
            "titancore/py.typed",
            "titancore-1.2.3.dist-info/METADATA",
            "titancore-1.2.3.dist-info/entry_points.txt",
            "titancore-1.2.3.dist-info/licenses/LICENSE",
            "titancore-1.2.3.dist-info/licenses/THIRD_PARTY_NOTICES.md",
        ],
        "Name: titancore\nVersion: 1.2.3\nRequires-Python: >=3.12\n",
    )

    assert any("obsolete entry points" in error for error in errors)


def test_sdist_contains_build_inputs_without_development_governance() -> None:
    """Accept a source archive with source and required legal metadata.

    The distribution excludes repository-specific agent instructions while
    retaining the files needed to rebuild and attribute the package.
    """
    members = [
        "titancore-1.2.3/pyproject.toml",
        "titancore-1.2.3/src/titancore/__init__.py",
        "titancore-1.2.3/LICENSE",
        "titancore-1.2.3/THIRD_PARTY_NOTICES.md",
    ]

    assert validate_sdist(members) == []


def test_sdist_rejects_repository_instructions_and_missing_license() -> None:
    """Reject development instruction files or missing source metadata.

    A source archive must not distribute agent policy as runtime material.
    """
    errors = validate_sdist(
        [
            "titancore-1.2.3/pyproject.toml",
            "titancore-1.2.3/src/titancore/__init__.py",
            "titancore-1.2.3/src/titancore/AGENTS.md",
        ]
    )

    assert any("AGENTS.md" in error for error in errors)
    assert any("LICENSE" in error for error in errors)


def test_sdist_validator_rejects_empty_inventory() -> None:
    """Fail closed if archive inspection returns no members.

    Empty inventories can otherwise appear valid when required checks are
    based only on absence of forbidden paths.
    """
    with pytest.raises(ValueError, match="must not be empty"):
        validate_sdist([])
