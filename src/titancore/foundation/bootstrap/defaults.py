"""Define the framework's default bootstrapper sequence.

Applications may replace this sequence through ``bootstrap_with``.
"""

from __future__ import annotations

from titancore.contracts import Application, Bootstrapper
from titancore.foundation.bootstrap.load_configuration import LoadConfiguration
from titancore.foundation.bootstrap.load_environment_variables import (
    LoadEnvironmentVariables,
)
from titancore.foundation.bootstrap.load_logging import LoadLogging

type BootstrapperDefinition = (
    type[Bootstrapper[Application]] | Bootstrapper[Application]
)

DEFAULT_BOOTSTRAPPERS: tuple[type[Bootstrapper[Application]], ...] = (
    LoadEnvironmentVariables,
    LoadConfiguration,
    LoadLogging,
)


def default_bootstrappers() -> tuple[type[Bootstrapper[Application]], ...]:
    """Return the framework's default bootstrapper classes.

    Returns:
        A fresh tuple that callers may replace without mutating defaults.
    """
    return DEFAULT_BOOTSTRAPPERS


__all__ = [
    "DEFAULT_BOOTSTRAPPERS",
    "BootstrapperDefinition",
    "default_bootstrappers",
]
