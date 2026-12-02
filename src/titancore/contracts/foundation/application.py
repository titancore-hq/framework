"""Define the application contract.

The application owns registered services and their lifecycle.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path
    from types import TracebackType

    from titancore.contracts.container import Container
    from titancore.contracts.foundation.bootstrapper import Bootstrapper


@runtime_checkable
class Application(Protocol):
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

    def __getitem__(self, key: object) -> object:
        """Resolve an application registration through array access.

        Args:
            key: Key used to look up the value.
        """
        ...

    def instance(self, abstract: object, value: object) -> Self:
        """Register an application instance through the public container.

        Args:
            abstract: Service key used for subsequent resolution.
            value: Value supplied to the operation.
        """
        ...

    def register(self, provider: object) -> Self:
        """Register a native provider through the application container.

        Args:
            provider: Service provider to register with the application.
        """
        ...

    def alias(self, abstract: object, alias: object) -> Self:
        """Register an alternate application key.

        Args:
            alias: Alternate name for the registered service.
            abstract: Service key used for subsequent resolution.
        """
        ...

    @property
    def environment_file_path(self) -> Path:
        """Get the full path to the environment file.

        Returns:
            Selected environment file under the application root.
        """
        ...

    @property
    def services(self) -> Container:
        """Get the application service container.

        Returns:
            Container used for application service resolution.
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

    async def startup(self) -> None:
        """Start the application.

        Run startup callbacks and start the container before serving requests.
        """
        ...

    async def shutdown(self) -> None:
        """Shut down the application.

        Run termination callbacks and release container resources.
        """
        ...

    async def __aenter__(self) -> Self:
        """Start the application for an asynchronous context.

        Returns:
            Application with its startup sequence complete.
        """
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Shut down the application and release its resources.

        Release application resources when the context exits.
        """
        ...


__all__ = ["Application"]
