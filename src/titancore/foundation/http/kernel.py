"""Compose the FastAPI host and application HTTP lifecycle.

The application remains focused on composition and lifecycle state.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from inspect import getattr_static
from typing import TYPE_CHECKING, Any, cast

from dishka.integrations.fastapi import (
    FastapiProvider as _FastapiProvider,
)
from dishka.integrations.fastapi import setup_dishka as _setup_dishka
from fastapi import Depends, FastAPI
from starlette.middleware.base import BaseHTTPMiddleware

from titancore.container import Provider, Scope
from titancore.facades import App
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.http.context import request_context
from titancore.http.service_provider import HttpServiceProvider
from titancore.routing import RoutingServiceProvider, install_routes

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from dishka import AsyncContainer as _AsyncContainer
    from starlette.middleware.base import RequestResponseEndpoint
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.types import ExceptionHandler

    from titancore.contracts.foundation.application import MiddlewareSpec
    from titancore.foundation.application import Application


class Kernel:
    """Own the FastAPI host for one application instance.

    The kernel keeps HTTP-specific implementation details out of Application.
    """

    def __init__(self, application: Application) -> None:
        """Create the HTTP host and register its framework provider.

        Args:
            application: Application whose lifecycle owns this host.
        """
        self._application = application
        self._asgi = FastAPI(
            lifespan=self._lifespan, dependencies=[Depends(request_context)]
        )
        self._configured = False
        self._route_provider = RoutingServiceProvider()
        # The kernel registers its framework provider before startup.
        application.register(self._route_provider)
        application.register(_FastapiProvider())
        application.register(HttpServiceProvider())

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

        app = self._application
        self._apply_middleware(app.middleware)
        configured_router = app.routing_router
        health_paths = app.health_paths
        if configured_router is not None:
            self._route_provider.use_router(configured_router)
        router = self._route_provider.load_api_routes(
            self._application.base_path, app.api_path
        )
        controllers = Provider()
        selected: set[type] = set()
        for route in router.routes:
            action = route.action
            if not isinstance(action, tuple):
                continue
            controller, method = cast("tuple[type, str]", action)
            descriptor = getattr_static(controller, method, None)
            if isinstance(descriptor, (staticmethod, classmethod)):
                continue
            if controller not in selected and not self._application.bound(
                controller
            ):
                controllers.provide_service(controller, scope=Scope.REQUEST)
                selected.add(controller)
        if selected:
            self._application.register(controllers)
        install_routes(
            self._asgi,
            router,
            resolver=self._resolve_controller,
        )
        for health_path in health_paths:
            self._asgi.get(health_path, include_in_schema=False)(self._health)

        self._apply_exceptions(app.exception_handlers)

        _setup_dishka(self._native_container(), self._asgi)
        self._configured = True

    def _apply_middleware(self, specs: tuple[MiddlewareSpec, ...]) -> None:
        """Apply builder middleware inside the kernel dispatch middleware.

        Builder middleware runs inside the kernel dispatch middleware,
        which is added last so it remains the outermost layer.

        Args:
            specs: Builder-supplied middleware specifications.
        """
        for spec in specs:
            if isinstance(spec, tuple):
                # Starlette types middleware options as Any at this boundary.
                options = cast("dict[str, Any]", spec[1])
                self._asgi.add_middleware(spec[0], **options)
            else:
                self._asgi.add_middleware(spec)
        self._asgi.add_middleware(BaseHTTPMiddleware, dispatch=self._dispatch)

    def _apply_exceptions(
        self, custom: dict[type[Exception], ExceptionHandler]
    ) -> None:
        """Apply default and builder-supplied exception handlers.

        Default handlers are registered by the exception-handler
        bootstrapper; builder-supplied handlers merge over them, so a
        handler for the same exception type replaces the default.

        Args:
            custom: Builder-supplied exception handlers.
        """
        app = self._application
        defaults: dict[type[Exception], ExceptionHandler] = {}
        if app.bound("exception_handlers"):
            defaults = cast(
                "dict[type[Exception], ExceptionHandler]",
                app.make("exception_handlers"),
            )
        for exc_type, handler in {**defaults, **custom}.items():
            self._asgi.add_exception_handler(exc_type, handler)

    async def _health(self) -> dict[str, str]:
        """Return framework health status for probe requests.

        Returns:
            Minimal liveness payload served at configured health paths.
        """
        return {"status": "ok"}

    async def _dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Run the request with facade resolution bound to this kernel.

        Concurrent hosts keep independent application owners. The
        request-scoped dependency graph itself travels on the request
        via the resolver integration.
        """
        with App.using(self._application):
            return await call_next(request)

    async def _resolve_controller(
        self, container: _AsyncContainer | None, controller: object
    ) -> object:
        """Resolve a route controller from the active request graph.

        Unregistered controller classes retain constructor injection.

        Args:
            container: Request-scoped dependency graph for this request.
            controller: Controller class to construct.

        Returns:
            The request-scoped controller instance.
        """
        # The compiler always supplies the request container it found
        # on the injected request; direct calls may pass None instead.
        resolved_container = cast("_AsyncContainer", container)
        return await resolved_container.get(controller)

    def _native_container(self) -> _AsyncContainer:
        """Get the current dependency graph for HTTP request scopes.

        Pre-startup registration can replace the graph after configuration.
        """
        app = self._application
        return app.native_container()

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
        async with self._application:
            self._asgi.state.dishka_container = self._native_container()
            yield


__all__ = ["Kernel"]
