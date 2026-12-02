"""Define the application contract.

The application owns registered services and their lifecycle.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

from titancore.contracts.container import Container

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

    from titancore.contracts.foundation.bootstrapper import Bootstrapper


@runtime_checkable
class Application(Container, Protocol):
    """Define the contract for an application.

    The application owns registered services and their lifecycle.
    """

    @property
    def base_path(self) -> Path:
        """Get the base path of the application.

        Returns:
            Resolved application root.
        """
        ...

    @property
    def environment_file_path(self) -> Path:
        """Get the full path to the environment file.

        Returns:
            Selected environment file under the application root.
        """
        ...

    def path(self, *parts: str) -> Path:
        """Get a path relative to the application base path.

        Args:
            parts: Trusted relative path segments.
        """
        ...

    def load_environment_from(self, file: str) -> Self:
        """Set the environment file name.

        Args:
            file: Trusted filename relative to the application root.
        """
        ...

    def has_been_bootstrapped(self) -> bool:
        """Determine if the application has been bootstrapped.

        Returns:
            Whether every bootstrapper completed successfully.
        """
        ...

    def bootstrap_with(
        self,
        bootstrappers: Iterable[
            Bootstrapper[Application] | type[Bootstrapper[Application]]
        ],
    ) -> None:
        """Run the supplied bootstrapper sequence.

        Args:
            bootstrappers: Bootstrapper instances or classes in execution order.
        """
        ...

    def booting(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback before application startup.

        Args:
            callback: Callable invoked by the operation.
        """
        ...

    def booted(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback after application startup.

        Args:
            callback: Callable invoked by the operation.
        """
        ...

    def terminating(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback before application shutdown.

        Args:
            callback: Callable invoked by the operation.
        """
        ...

    def is_booted(self) -> bool:
        """Determine whether application startup completed.

        Returns:
            Whether application startup completed.
        """
        ...


__all__ = ["Application"]
