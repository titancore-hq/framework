"""Verify typed defaults and environment parsing for standard settings.

Application configuration validates hashing policy before provider startup.
"""

from pathlib import Path

import pytest

from titanspan.config import Repository, SettingsValidationError
from titanspan.config.application import ApplicationSettings
from titanspan.hashing import HashingConfiguration

pytestmark = pytest.mark.unit
_BCRYPT_ROUNDS = 13


def test_application_settings_parse_hashing_environment(
    tmp_path: Path,
) -> None:
    """Parse nested hashing settings and expose them through Config values.

    Args:
        tmp_path: Temporary directory fixture root.

    Returns:
        None.
    """
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"HASHING__DRIVER=bcrypt\nHASHING__BCRYPT__ROUNDS={_BCRYPT_ROUNDS}\n",
        encoding="utf-8",
    )

    settings = ApplicationSettings.from_environment(env_file=env_file)
    repository = Repository(settings.to_dict())
    configuration = HashingConfiguration.from_repository(repository)

    assert configuration.driver == "bcrypt"
    assert configuration.bcrypt.rounds == _BCRYPT_ROUNDS


def test_application_settings_reject_unsafe_hashing_costs(
    tmp_path: Path,
) -> None:
    """Reject weak Bcrypt settings at the typed configuration boundary.

    Invalid setting values are hidden by the native validation exception.

    Args:
        tmp_path: Temporary directory fixture root.
    """
    env_file = tmp_path / ".env"
    env_file.write_text("HASHING__BCRYPT__ROUNDS=11\n", encoding="utf-8")

    with pytest.raises(SettingsValidationError) as captured:
        ApplicationSettings.from_environment(env_file=env_file)

    assert captured.value.fields == ("hashing.bcrypt.rounds",)
