"""Define the application contract.

The application owns registered services and their lifecycle.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

from titancore.contracts.container import Container

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from pathlib import Path

    from fastapi import FastAPI
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.types import ExceptionHandler

    from titancore.container import Provider
    from titancore.contracts.foundation.bootstrapper import Bootstrapper
    from titancore.contracts.routing import Router

type MiddlewareSpec = (
    type[BaseHTTPMiddleware]
    | tuple[type[BaseHTTPMiddleware], Mapping[str, object]]
)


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

    @property
    def routing_router(self) -> Router | None:
        """Get the builder-supplied router, if any.

        Returns:
            Supplied router, or ``None`` for file-based discovery.
        """
        ...

    @property
    def health_paths(self) -> tuple[str, ...]:
        """Get the builder-supplied health route paths.

        Returns:
            Absolute health paths in supply order.
        """
        ...

    @property
    def middleware(self) -> tuple[MiddlewareSpec, ...]:
        """Get the builder-supplied middleware specifications.

        Returns:
            Middleware classes and ``(class, options)`` pairs.
        """
        ...

    @property
    def exception_handlers(self) -> dict[type[Exception], ExceptionHandler]:
        """Get the builder-supplied exception handlers.

        Returns:
            A copy of the exception type to handler mapping.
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

    @classmethod
    def configure(cls, base_path: str | Path) -> Self:
        """Create an application rooted at the given trusted path.

        Args:
            base_path: Trusted application root.
        """
        ...

    def with_providers(
        self,
        *providers: (
            type[Provider] | Provider | Iterable[type[Provider] | Provider]
        ),
    ) -> Self:
        """Register application service providers with the application.

        Args:
            providers: Provider classes, provider instances, or iterables
                of provider classes and instances.
        """
        ...

    @property
    def commands_path(self) -> Path | None:
        """Get the builder-supplied console routes path, if any.

        Returns:
            Resolved console routes file, or ``None`` for the
            conventional ``routes/console.py`` location.
        """
        ...

    @property
    def api_path(self) -> Path | None:
        """Get the builder-supplied API routes file path, if any.

        Returns:
            Resolved API routes file, or ``None`` for the conventional
            ``routes/api.py`` location.
        """
        ...

    def with_routing(
        self,
        *,
        api: Router | str | Path | None = None,
        commands: str | Path | None = None,
        health: Iterable[str] = (),
    ) -> Self:
        """Supply the HTTP route catalogs, console routes, and health paths.

        Args:
            api: Router whose declarations the HTTP kernel compiles, or
                a routes file path loaded instead of discovering
                ``routes/api.py``.
            commands: Console routes file loaded by the console kernel
                instead of the conventional ``routes/console.py``.
            health: Absolute paths served as simple health endpoints.
        """
        ...

    def with_middleware(
        self,
        *middleware: MiddlewareSpec,
    ) -> Self:
        """Add middleware classes applied by the HTTP kernel.

        Args:
            middleware: Middleware classes or ``(class, options)`` pairs.
        """
        ...

    def with_exceptions[E: Exception](
        self,
        handlers: Mapping[type[E], ExceptionHandler],
    ) -> Self:
        """Add exception handlers applied by the HTTP kernel.

        Args:
            handlers: Exception types mapped to their handlers.
        """
        ...

    def create(self) -> FastAPI:
        """Create the ASGI application for this application.

        Returns:
            The configured FastAPI host owned by the HTTP kernel.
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


__all__ = ["Application", "MiddlewareSpec"]
