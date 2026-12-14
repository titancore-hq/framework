"""Verify the small public container API follows naming conventions.

The container boundary preserves framework-owned names while hiding resolver
implementation details.
"""

import re
import tomllib
from inspect import getmembers
from pathlib import Path
from typing import cast

import pytest

from titancore import Application, ApplicationLifecycleError, container
from titancore.container import Provider, Scope, provide
from titancore.foundation.http import FromContainer, inject

pytestmark = pytest.mark.unit
PUBLIC_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def _toml_table(value: object) -> dict[str, object]:
    """Validate and narrow one parsed TOML mapping.

    Args:
        value: Parsed TOML value expected to be a mapping.

    Returns:
        The string-keyed mapping.
    """
    assert isinstance(value, dict)
    return cast("dict[str, object]", value)


def test_ruff_keeps_naming_rules_enabled() -> None:
    """Keep Ruff's naming and builtin-shadowing checks enabled.

    The repository's focused lint command repeats these checks without
    accepting inline suppressions.
    """
    project_root = Path(__file__).resolve().parents[3]
    config = tomllib.loads(
        (project_root / "pyproject.toml").read_text(encoding="utf-8")
    )
    tool = _toml_table(config.get("tool"))
    ruff = _toml_table(tool.get("ruff"))
    lint = _toml_table(ruff.get("lint"))
    selected = lint.get("select")

    assert isinstance(selected, list)
    assert "N" in selected
    assert "A" in selected
    assert "ruff check --select N,A --ignore-noqa ." in (
        project_root / "Makefile"
    ).read_text(encoding="utf-8")


def test_application_public_methods_use_snake_case() -> None:
    """Expose documented application methods with canonical Python names.

    This check covers only the retained framework API and its dependency
    integration; removed feature API names are not compatibility contracts.
    """
    public_methods = {
        name
        for name, value in getmembers(Application)
        if not name.startswith("_") and callable(value)
    }

    assert public_methods == {
        "alias",
        "bind",
        "bind_if",
        "bound",
        "has_been_bootstrapped",
        "call",
        "flush",
        "forget_instance",
        "get",
        "instance",
        "load_environment_from",
        "make",
        "native_container",
        "path",
        "rebind",
        "resolved",
        "register",
        "singleton",
        "configure",
        "with_providers",
        "with_routing",
        "with_middleware",
        "with_exceptions",
        "create",
        "singleton_if",
        "bootstrap_with",
        "booting",
        "booted",
        "terminating",
        "is_booted",
        "shutdown",
        "startup",
    }
    assert all(PUBLIC_NAME.fullmatch(name) for name in public_methods)
    assert isinstance(Application, type)
    assert isinstance(ApplicationLifecycleError, type)
    assert all(
        value is not None
        for value in (FromContainer, Provider, Scope, inject, provide)
    )


def test_container_boundary_exposes_only_framework_names() -> None:
    """Keep resolver-specific lifecycle objects out of the public boundary.

    Container lifecycle and FastAPI wiring are internal composition details;
    applications need provider declarations and request injection only.
    """
    assert container.__all__ == [
        "Container",
        "Provider",
        "Scope",
        "provide",
    ]
    assert not hasattr(container, "AsyncContainer")
    assert not hasattr(container, "FastapiProvider")
    assert not hasattr(container, "setup_fastapi")
    assert not hasattr(container, "FromContainer")
    assert not hasattr(Provider(), "provide")
