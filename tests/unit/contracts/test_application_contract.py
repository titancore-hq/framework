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
    def api_path(self) -> None:
        """Return no API routes path for structural inspection.

        Returns:
            ``None`` because the conventional location applies here.
        """
        return None

    @property
    def commands_path(self) -> None:
        """Return no commands path for structural inspection.

        Returns:
            ``None`` because the conventional location applies here.
        """
        return None

    @property
    def routing_router(self) -> None:
        """Return no supplied router for structural inspection.

        Returns:
            ``None`` because no file discovery is configured here.
        """
        return None

    @property
    def health_paths(self) -> tuple[str, ...]:
        """Return no health paths for structural inspection.

        Returns:
            Empty health path collection.
        """
        return ()

    @property
    def middleware(self) -> tuple[object, ...]:
        """Return no middleware for structural inspection.

        Returns:
            Empty middleware collection.
        """
        return ()

    @property
    def exception_handlers(self) -> dict[object, object]:
        """Return no exception handlers for structural inspection.

        Returns:
            Empty handler mapping.
        """
        return {}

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

    @classmethod
    def configure(cls, base_path: object) -> Self:
        """Accept a trusted application root for structural inspection.

        Args:
            base_path: Trusted application root.
        """
        del base_path
        return cls()

    def with_providers(self, *providers: object) -> Self:
        """Accept application provider declarations.

        Args:
            providers: Provider declarations unused by this structural fixture.
        """
        del providers
        return self

    def with_routing(self, **options: object) -> Self:
        """Accept routing builder declarations.

        Args:
            options: Routing declarations unused by this structural fixture.
        """
        del options
        return self

    def with_middleware(self, *middleware: object) -> Self:
        """Accept middleware builder declarations.

        Args:
            middleware: Declarations unused by this structural fixture.
        """
        del middleware
        return self

    def with_exceptions(self, handlers: object) -> Self:
        """Accept exception handler declarations.

        Args:
            handlers: Declarations unused by this structural fixture.
        """
        del handlers
        return self

    def create(self) -> object:
        """Return a placeholder ASGI application for structural inspection.

        Returns:
            Placeholder unused by this structural fixture.
        """
        return object()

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
        "routing_router",
        "api_path",
        "commands_path",
        "health_paths",
        "middleware",
        "exception_handlers",
        "path",
        "load_environment_from",
        "has_been_bootstrapped",
        "bootstrap_with",
        "configure",
        "with_providers",
        "with_routing",
        "with_middleware",
        "with_exceptions",
        "create",
        "booting",
        "booted",
        "terminating",
        "is_booted",
    }
    for name in ("bind", "singleton", "instance", "register", "get", "call"):
        assert hasattr(Application, name)
