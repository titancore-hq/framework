"""Compose application settings and providers over FastAPI and Dishka.

Foundation owns application paths and lifecycle. FastAPI owns ASGI routing,
while Dishka owns dependency graph construction and resource finalization.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Self

from dishka import AsyncContainer, Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import FastAPI

from titanspan.contracts import Application as ApplicationContract
from titanspan.foundation.bootstrap import (
    LoadEnvironmentVariables,
)
from titanspan.foundation.exceptions import ApplicationLifecycleError
from titanspan.support import Env

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from types import TracebackType

    from titanspan.config import Settings


class Application(ApplicationContract):
    """Own application paths, settings, providers, and ASGI lifecycle.

    The application passes providers and settings to Dishka and exposes its
    FastAPI host for application-owned routes.
    """

    def __init__(
        self,
        base_path: str | Path | None = None,
        *,
        providers: tuple[Provider, ...] = (),
        settings: Settings | None = None,
    ) -> None:
        """Create the FastAPI host and the delegated Dishka container.

        Args:
            base_path: Trusted application root. The current working
                directory is used when omitted.
            providers: Dishka providers used to build the application graph.
            settings: Validated application settings registered in Dishka's
                application scope.
        """
        root = Path.cwd() if base_path is None else Path(base_path)

        self._base_path = root.expanduser().resolve()
        self._environment_file = ".env"
        self._env = Env()

        self._bootstrapped = False
        self._started = False
        self._closed = False

        selected_providers = list(providers)
        context: dict[object, object] = {}

        if settings is not None:
            settings_type = type(settings)

            settings_provider = Provider()
            settings_provider.from_context(
                provides=settings_type,
                scope=Scope.APP,
            )

            selected_providers.append(settings_provider)
            context[settings_type] = settings

        selected_providers.append(FastapiProvider())

        self._container = make_async_container(
            *selected_providers,
            context=context,
        )

        self._asgi = FastAPI(lifespan=self._lifespan)

        setup_dishka(self._container, self._asgi)

    @property
    def asgi(self) -> FastAPI:
        """Return the FastAPI application for routes and ASGI hosts.

        Returns:
            The FastAPI application configured with Dishka integration.
        """
        return self._asgi

    @property
    def base_path(self) -> Path:
        """Return the resolved application root.

        Returns:
            The root selected when this application was constructed.
        """
        return self._base_path

    @property
    def env(self) -> Env:
        """Return the application environment repository.

        Returns:
            The mutable environment repository populated during bootstrap.
        """
        return self._env

    @property
    def environment_file_path(self) -> Path:
        """Return the full path to the environment file.

        Returns:
            The configured environment file beneath the application root.
        """
        return self.path(self._environment_file)

    @property
    def services(self) -> AsyncContainer:
        """Return the started Dishka container.

        Returns:
            The application-owned dependency container.

        Raises:
            ApplicationLifecycleError: If startup has not completed or the
                application has already shut down.
        """
        if not self._started or self._closed:
            message = "Application services are available after startup."

            raise ApplicationLifecycleError(message)

        return self._container

    def path(self, *parts: str) -> Path:
        """Join trusted path segments beneath the application root.

        Args:
            *parts: Trusted relative path segments.

        Returns:
            The joined path. This helper does not validate untrusted input.
        """
        return self._base_path.joinpath(*parts)

    def load_environment_from(self, file: str) -> Self:
        """Select the environment file loaded during bootstrap.

        Args:
            file: Trusted filename relative to the application root.

        Returns:
            This application for fluent configuration.

        Raises:
            ApplicationLifecycleError: If bootstrap or shutdown has begun.
        """
        if self._bootstrapped or self._closed:
            message = (
                "The environment file cannot be changed after "
                "bootstrap or shutdown."
            )

            raise ApplicationLifecycleError(message)

        self._environment_file = file

        return self

    def has_been_bootstrapped(self) -> bool:
        """Determine if the application has been bootstrapped.

        Returns:
            Whether environment loading has completed.
        """
        return self._bootstrapped

    def bootstrap(self) -> None:
        """Load environment values once before service startup.

        Raises:
            ApplicationLifecycleError: If the application is already closed.
        """
        if self._closed:
            message = "A closed application cannot be bootstrapped."

            raise ApplicationLifecycleError(message)

        if self.has_been_bootstrapped():
            return

        LoadEnvironmentVariables().bootstrap(self)

        self._bootstrapped = True

    async def startup(self) -> None:
        """Bootstrap the application and make its services available.

        Raises:
            ApplicationLifecycleError: If startup already completed or the
                application has been shut down.
        """
        if self._closed or self._started:
            message = "Application startup is only available once."

            raise ApplicationLifecycleError(message)

        self.bootstrap()

        await self._container.__aenter__()
        self._started = True

    async def shutdown(self) -> None:
        """Close the application-owned container once.

        Dishka finalizes any resources resolved during application use.
        Repeated shutdown calls are safe.
        """
        await self._close(None)

    async def __aenter__(self) -> Self:
        """Start the application for an asynchronous context.

        Returns:
            This started application.
        """
        await self.startup()

        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close services and pass any body exception to Dishka.

        Args:
            exc_type: Exception class raised in the context, if any.
            exc: Exception raised in the context, if any.
            traceback: Traceback associated with the body exception.
        """
        del exc_type, traceback

        await self._close(exc)

    @asynccontextmanager
    async def _lifespan(
        self,
        _asgi: FastAPI,
    ) -> AsyncGenerator[None, None]:
        """Pair ASGI startup and shutdown with the application container.

        Args:
            _asgi: FastAPI host that owns this lifespan callback.

        Yields:
            Control to the ASGI host while services are available.
        """
        await self.startup()

        try:
            yield
        finally:
            await self.shutdown()

    async def _close(self, exception: BaseException | None) -> None:
        """Close the container and terminate the application lifecycle.

        Args:
            exception: Exception from the application context, if any.
        """
        if self._closed:
            return

        self._started = False
        self._closed = True

        await self._container.close(exception)


__all__ = ["Application"]
