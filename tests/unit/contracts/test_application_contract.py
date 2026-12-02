"""Verify the structural application contract.

This declaration defines a documented Titancore boundary.
"""

from pathlib import Path

import pytest

from titancore.contracts import Application

pytestmark = pytest.mark.unit


class FakeApplication:
    """Provide the members required by the application protocol.

    This declaration defines a documented Titancore boundary.
    """

    def __init__(self) -> None:
        """Create a fake application with stable values for inspection.

        This declaration defines a documented Titancore boundary.
        """
        self._base_path = Path("titancore")
        self._registrations: dict[object, object] = {}
        self._services = object()

    @property
    def base_path(self) -> Path:
        """Return the fake application root.

        This declaration defines a documented Titancore boundary.
        """
        return self._base_path

    def __getitem__(self, key: object) -> object:
        """Resolve one fake application registration.

        Args:
            key: Registration key to resolve.

        Returns:
            The fake registration.
        """
        return self._registrations[key]

    def instance(self, abstract: object, value: object) -> "FakeApplication":
        """Register one fake application instance.

        Args:
            abstract: Registration key.
            value: Registration value.

        Returns:
            This fake application for fluent composition.
        """
        self._registrations[abstract] = value
        return self

    def register(self, provider: object) -> "FakeApplication":
        """Accept one native provider through the fake application API.

        Args:
            provider: Provider accepted by the fake application.

        Returns:
            This fake application for fluent composition.
        """
        del provider
        return self

    def alias(self, abstract: object, alias: object) -> "FakeApplication":
        """Register one fake alias for an existing registration.

        Args:
            abstract: Existing registration key.
            alias: Alternate registration key.

        Returns:
            This fake application for fluent composition.
        """
        self._registrations[alias] = self._registrations[abstract]
        return self

    @property
    def environment_file_path(self) -> Path:
        """Return the fake environment file path.

        This declaration defines a documented Titancore boundary.
        """
        return self._base_path / ".env"

    @property
    def services(self) -> object:
        """Return the fake service container.

        This declaration defines a documented Titancore boundary.
        """
        return self._services

    def path(self, *parts: str) -> Path:
        """Join trusted path parts below the fake root.

        This declaration defines a documented Titancore boundary.
        """
        return self._base_path.joinpath(*parts)

    def load_environment_from(self, file: str) -> "FakeApplication":
        """Return the fake application after accepting a file name.

        This declaration defines a documented Titancore boundary.
        """
        del file
        return self

    def has_been_bootstrapped(self) -> bool:
        """Report the fake bootstrap state.

        This declaration defines a documented Titancore boundary.
        """
        return False

    def bootstrap_with(self, bootstrappers: object) -> None:
        """Provide the externally supplied bootstrapper operation.

        This declaration defines a documented Titancore boundary.
        """
        del bootstrappers

    def booting(self, callback: object) -> "FakeApplication":
        """Provide the startup callback registration operation.

        Args:
            callback: Callback accepted by the fake application.

        Returns:
            This fake application for fluent composition.
        """
        del callback
        return self

    def booted(self, callback: object) -> "FakeApplication":
        """Provide the post-startup callback registration operation.

        Args:
            callback: Callback accepted by the fake application.

        Returns:
            This fake application for fluent composition.
        """
        del callback
        return self

    def terminating(self, callback: object) -> "FakeApplication":
        """Provide the shutdown callback registration operation.

        Args:
            callback: Callback accepted by the fake application.

        Returns:
            This fake application for fluent composition.
        """
        del callback
        return self

    def is_booted(self) -> bool:
        """Report that the fake application is not started.

        Returns:
            Always false for this structural test double.
        """
        return False

    async def startup(self) -> None:
        """Provide the asynchronous startup operation.

        This declaration defines a documented Titancore boundary.
        """

    async def shutdown(self) -> None:
        """Provide the asynchronous shutdown operation.

        This declaration defines a documented Titancore boundary.
        """

    async def __aenter__(self) -> "FakeApplication":
        """Return the fake application from an async context.

        This declaration defines a documented Titancore boundary.
        """
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object | None,
    ) -> None:
        """Complete the fake asynchronous context.

        This declaration defines a documented Titancore boundary.
        """
        del exc_type, exc, traceback


def test_application_protocol_accepts_structural_implementation() -> None:
    """Recognize an object that implements every application member.

    This declaration defines a documented Titancore boundary.
    """
    assert isinstance(FakeApplication(), Application)


def test_application_protocol_exposes_expected_public_names() -> None:
    """Keep protocol names aligned with the concrete application API.

    This declaration defines a documented Titancore boundary.
    """
    names = {name for name in Application.__dict__ if not name.startswith("_")}

    assert names == {
        "base_path",
        "instance",
        "register",
        "alias",
        "environment_file_path",
        "services",
        "path",
        "load_environment_from",
        "has_been_bootstrapped",
        "bootstrap_with",
        "booting",
        "booted",
        "terminating",
        "is_booted",
        "startup",
        "shutdown",
    }
