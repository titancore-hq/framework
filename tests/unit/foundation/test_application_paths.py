"""Verify application path resolution.

These tests cover explicit roots and the working-directory default.
"""

from pathlib import Path

import pytest

from titanspan import Application

pytestmark = pytest.mark.unit


def test_application_resolves_paths_from_its_base(
    tmp_path: Path,
) -> None:
    """Resolve application paths from an explicit root.

    Nested trusted segments remain beneath the selected base directory.
    """
    application = Application(base_path=tmp_path)

    assert application.base_path == tmp_path.resolve()
    assert application.path("config", "settings.toml") == (
        tmp_path.resolve() / "config" / "settings.toml"
    )


def test_application_defaults_to_the_current_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Use the working directory when no explicit base path is given.

    This keeps default application setup conventional for local projects.
    """
    monkeypatch.chdir(tmp_path)

    assert Application().base_path == tmp_path.resolve()
