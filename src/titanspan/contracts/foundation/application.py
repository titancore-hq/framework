"""Define the application contract.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path
    from types import TracebackType

    from titanspan.contracts.container import Container
    from titanspan.contracts.foundation.bootstrapper import Bootstrapper


@runtime_checkable
class Application(Protocol):
    """Define the contract for an application.

    This declaration defines a documented Titanspan boundary.
    """

    @property
    def base_path(self) -> Path:
        """Get the base path of the application.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def __getitem__(self, key: object) -> object:
        """Resolve an application registration through array access.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def instance(self, abstract: object, value: object) -> Self:
        """Register an application instance through the public container.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def register(self, provider: object) -> Self:
        """Register a native provider through the application container.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def alias(self, abstract: object, alias: object) -> Self:
        """Register an alternate application key.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    @property
    def environment_file_path(self) -> Path:
        """Get the full path to the environment file.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    @property
    def services(self) -> Container:
        """Get the application service container.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def path(self, *parts: str) -> Path:
        """Get a path relative to the application base path.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def load_environment_from(self, file: str) -> Self:
        """Set the environment file name.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def has_been_bootstrapped(self) -> bool:
        """Determine if the application has been bootstrapped.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def bootstrap_with(
        self,
        bootstrappers: Iterable[Bootstrapper[Application]],
    ) -> None:
        """Run the supplied bootstrapper sequence.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def booting(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback before application startup.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def booted(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback after application startup.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def terminating(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback before application shutdown.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def is_booted(self) -> bool:
        """Determine whether application startup completed.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    async def startup(self) -> None:
        """Start the application.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    async def shutdown(self) -> None:
        """Shut down the application.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    async def __aenter__(self) -> Self:
        """Start the application for an asynchronous context.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Shut down the application and release its resources.

        This declaration defines a documented Titanspan boundary.
        """
        ...


__all__ = ["Application"]
