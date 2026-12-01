"""Verify the structural application contract.

This declaration defines a documented Titanspan boundary.
"""

from pathlib import Path

import pytest
from fastapi import FastAPI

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
        self._asgi = FastAPI()
        self._base_path = Path("titanspan")
        self._env = object()
        self._services = object()

    @property
    def asgi(self) -> FastAPI:
        """Return the fake ASGI host.

        This declaration defines a documented Titanspan boundary.
        """
        return self._asgi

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
        "asgi",
        "base_path",
        "env",
        "environment_file_path",
        "services",
        "path",
        "load_environment_from",
        "has_been_bootstrapped",
        "bootstrap",
        "startup",
        "shutdown",
    }
