"""Verify the structural application contract.

This declaration defines a documented Titanspan boundary.
"""

from pathlib import Path

import pytest

from titanspan.contracts import Application

pytestmark = pytest.mark.unit


class FakeApplication:
    """Provide the members required by the application protocol.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self) -> None:
        """Create a fake application with stable values for inspection.

        This declaration defines a documented Titanspan boundary.
        """
        self._base_path = Path("titanspan")
        self._env = object()
        self._config = object()
        self._services = object()

    @property
    def base_path(self) -> Path:
        """Return the fake application root.

        This declaration defines a documented Titanspan boundary.
        """
        return self._base_path

    @property
    def env(self) -> object:
        """Return the fake environment repository.

        This declaration defines a documented Titanspan boundary.
        """
        return self._env

    @property
    def config(self) -> object:
        """Return the fake configuration repository.

        This declaration defines a documented Titanspan boundary.
        """
        return self._config

    @property
    def environment_file_path(self) -> Path:
        """Return the fake environment file path.

        This declaration defines a documented Titanspan boundary.
        """
        return self._base_path / ".env"

    @property
    def services(self) -> object:
        """Return the fake service container.

        This declaration defines a documented Titanspan boundary.
        """
        return self._services

    def path(self, *parts: str) -> Path:
        """Join trusted path parts below the fake root.

        This declaration defines a documented Titanspan boundary.
        """
        return self._base_path.joinpath(*parts)

    def load_environment_from(self, file: str) -> "FakeApplication":
        """Return the fake application after accepting a file name.

        This declaration defines a documented Titanspan boundary.
        """
        del file
        return self

    def has_been_bootstrapped(self) -> bool:
        """Report the fake bootstrap state.

        This declaration defines a documented Titanspan boundary.
        """
        return False

    def bootstrap(self) -> None:
        """Provide the synchronous bootstrap operation.

        This declaration defines a documented Titanspan boundary.
        """

    def bootstrap_with(self, bootstrappers: object) -> None:
        """Provide the externally supplied bootstrapper operation.

        This declaration defines a documented Titanspan boundary.
        """
        del bootstrappers

    def set_context(self, key: object, value: object) -> None:
        """Provide the native context binding operation.

        This declaration defines a documented Titanspan boundary.
        """
        del key, value

    async def startup(self) -> None:
        """Provide the asynchronous startup operation.

        This declaration defines a documented Titanspan boundary.
        """

    async def shutdown(self) -> None:
        """Provide the asynchronous shutdown operation.

        This declaration defines a documented Titanspan boundary.
        """

    async def __aenter__(self) -> "FakeApplication":
        """Return the fake application from an async context.

        This declaration defines a documented Titanspan boundary.
        """
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object | None,
    ) -> None:
        """Complete the fake asynchronous context.

        This declaration defines a documented Titanspan boundary.
        """
        del exc_type, exc, traceback


def test_application_protocol_accepts_structural_implementation() -> None:
    """Recognize an object that implements every application member.

    This declaration defines a documented Titanspan boundary.
    """
    assert isinstance(FakeApplication(), Application)


def test_application_protocol_exposes_expected_public_names() -> None:
    """Keep protocol names aligned with the concrete application API.

    This declaration defines a documented Titanspan boundary.
    """
    names = {name for name in Application.__dict__ if not name.startswith("_")}

    assert names == {
        "base_path",
        "env",
        "config",
        "environment_file_path",
        "services",
        "path",
        "load_environment_from",
        "has_been_bootstrapped",
        "bootstrap",
        "bootstrap_with",
        "set_context",
        "startup",
        "shutdown",
    }
