"""Compose the FastAPI host and application HTTP lifecycle.

The application remains focused on composition and lifecycle state.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from operator import attrgetter
from typing import TYPE_CHECKING, cast

from dishka.integrations.fastapi import (
    FastapiProvider as _FastapiProvider,
)
from dishka.integrations.fastapi import setup_dishka as _setup_dishka
from fastapi import FastAPI

from titanspan.foundation.bootstrap import default_bootstrappers
from titanspan.foundation.exception_handler import ExceptionHandler
from titanspan.routing import RouteServiceProvider, install_routes

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable

    from dishka import AsyncContainer as _AsyncContainer

    from titanspan.contracts.foundation.http import ApplicationHost


class Kernel:
    """Own the FastAPI host for one application instance.

    The kernel keeps HTTP-specific implementation details out of Application.
    """

    def __init__(self, application: ApplicationHost) -> None:
        """Create the HTTP host and register its framework provider.

        Args:
            application: Application whose lifecycle owns this host.
        """
        self._application = application
        self._asgi = FastAPI(lifespan=self._lifespan)
        self._configured = False
        self._route_provider = RouteServiceProvider(application.base_path)
        # The kernel registers its framework provider before startup.
        application.register(self._route_provider)
        application.register(_FastapiProvider())

    @property
    def asgi(self) -> FastAPI:
        """Return the configured FastAPI host.

        Routes can be registered on the returned ASGI application.
        """
        self.configure()
        return self._asgi

    def configure(self) -> None:
        """Connect the host to the active application services once.

        Configuration is idempotent so repeated application access is safe.
        """
        if self._configured:
            return

        if not self._application.has_been_bootstrapped():
            self._application.bootstrap_with(default_bootstrappers())

        router = self._route_provider.load_api_routes()
        install_routes(
            self._asgi,
            router,
            resolver=self._application.call,
        )

        exception_handler = cast(
            "ExceptionHandler",
            self._application.make(ExceptionHandler),
        )

        self._asgi.add_exception_handler(
            Exception,
            exception_handler.handle,
        )

        _setup_dishka(self._native_container(), self._asgi)
        self._configured = True

    def _native_container(self) -> _AsyncContainer:
        """Get the current dependency graph for HTTP request scopes.

        Pre-startup registration can replace the graph after configuration.
        """
        resolver = cast(
            "Callable[[], _AsyncContainer]",
            attrgetter("_native_container")(self._application),
        )
        return resolver()

    @asynccontextmanager
    async def _lifespan(
        self,
        _asgi: FastAPI,
    ) -> AsyncGenerator[None, None]:
        """Pair host lifespan events with application startup and shutdown.

        Args:
            _asgi: FastAPI host that owns this lifespan callback.

        Yields:
            Control to the ASGI host while services are available.
        """
        await self._application.startup()
        self._asgi.state.dishka_container = self._native_container()

        try:
            yield
        finally:
            await self._application.shutdown()


__all__ = ["Kernel"]
