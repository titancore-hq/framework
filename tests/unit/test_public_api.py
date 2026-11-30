"""Test the package root's intentionally small public surface.

The assertion verifies import metadata and the supported application symbol.
"""

from importlib.metadata import version
from pathlib import Path

import pytest

import titanspan

pytestmark = pytest.mark.unit


def test_package_version_comes_from_distribution_metadata() -> None:
    """Expose installed distribution metadata through the package root.

    The framework does not hard-code its version in the runtime package.
    """
    assert titanspan.__version__ == version("titanspan")
    assert isinstance(titanspan.Application, type)


def test_package_root_contains_only_public_exports() -> None:
    """Keep Python implementation modules inside their components.

    The root initializer defines the framework's public entry point.
    """
    root = Path(titanspan.__file__).parent
    assert {module.name for module in root.glob("*.py")} == {
        "__init__.py",
        "_application_context.py",
    }
