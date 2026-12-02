"""Verify the application contract inherits the full container boundary.

A structural implementation can reuse container behavior without Application.
"""

from pathlib import Path
from typing import Self

import pytest

from titancore.container import Container
from titancore.contracts import Application
from titancore.contracts.container import Container as ContainerContract

pytestmark = pytest.mark.unit


class StructuralApplication(Container):
    """Supply only application-specific members over a real container.

    This implementation deliberately does not inherit Application.
    """

    @property
    def base_path(self) -> Path:
        """Return the structural test application's root.

        Paths remain trusted application values.
        """
        return Path("titancore")

    @property
    def environment_file_path(self) -> Path:
        """Return the configured environment location.

        The structural contract does not require reading the file.
        """
        return self.base_path / ".env"

    def path(self, *parts: str) -> Path:
        """Join trusted application path components.

        Args:
            parts: Relative application components.
        """
        return self.base_path.joinpath(*parts)

    def load_environment_from(self, file: str) -> Self:
        """Accept an environment filename for structural inspection.

        Args:
            file: Trusted filename.
        """
        del file
        return self

    def has_been_bootstrapped(self) -> bool:
        """Report the unstarted structural fixture state.

        No application bootstrap is executed by this test double.
        """
        return False

    def bootstrap_with(self, bootstrappers: object) -> None:
        """Accept external bootstrap declarations.

        Args:
            bootstrappers: Declarations unused by this structural fixture.
        """
        del bootstrappers

    def booting(self, callback: object) -> Self:
        """Accept an application startup callback.

        Args:
            callback: Callback unused by this structural fixture.
        """
        del callback
        return self

    def booted(self, callback: object) -> Self:
        """Accept an application boot callback.

        Args:
            callback: Callback unused by this structural fixture.
        """
        del callback
        return self

    def terminating(self, callback: object) -> Self:
        """Accept an application termination callback.

        Args:
            callback: Callback unused by this structural fixture.
        """
        del callback
        return self

    def is_booted(self) -> bool:
        """Report the structural fixture's lifecycle state.

        The concrete container still owns all container lifecycle methods.
        """
        return False


def test_application_protocol_accepts_structural_implementation() -> None:
    """Require both application and container capabilities structurally.

    A container alone cannot satisfy application-specific path operations.
    """
    implementation = StructuralApplication()
    assert isinstance(implementation, Application)
    assert isinstance(implementation, ContainerContract)
    assert not isinstance(Container(), Application)


def test_application_protocol_exposes_expected_public_names() -> None:
    """Inherit container operations instead of duplicating their declarations.

    Every inherited public method remains visible to protocol consumers.
    """
    own = {name for name in Application.__dict__ if not name.startswith("_")}
    assert own == {
        "base_path",
        "environment_file_path",
        "path",
        "load_environment_from",
        "has_been_bootstrapped",
        "bootstrap_with",
        "booting",
        "booted",
        "terminating",
        "is_booted",
    }
    for name in ("bind", "singleton", "instance", "register", "get", "call"):
        assert hasattr(Application, name)
