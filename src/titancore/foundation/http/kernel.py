"""Compose the FastAPI host and application HTTP lifecycle.

The application remains focused on composition and lifecycle state.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from contextvars import ContextVar
from inspect import getattr_static
from typing import TYPE_CHECKING, cast

from dishka.integrations.fastapi import (
    FastapiProvider as _FastapiProvider,
)
from dishka.integrations.fastapi import setup_dishka as _setup_dishka
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from titancore.auth.exceptions import AuthenticationError
from titancore.authorization.exceptions import AuthorizationError
from titancore.container import Provider, Scope
from titancore.facades import App
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.foundation.exception_handler import ExceptionHandler
from titancore.http.context import request_context
from titancore.http.exceptions import RequestParsingError
from titancore.http.service_provider import HttpServiceProvider
from titancore.routing import RoutingServiceProvider, install_routes
from titancore.validation.exceptions import ValidationError

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from dishka import AsyncContainer as _AsyncContainer
    from starlette.middleware.base import RequestResponseEndpoint
    from starlette.requests import Request
    from starlette.responses import Response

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
        self._request_scope: ContextVar[_AsyncContainer] = ContextVar(
            "titancore_http_request_scope",
        )
        self._asgi = FastAPI(
            lifespan=self._lifespan, dependencies=[Depends(request_context)]
        )
        self._asgi.add_middleware(BaseHTTPMiddleware, dispatch=self._dispatch)
        self._configured = False
        self._route_provider = RoutingServiceProvider(application.base_path)
        # The kernel registers its framework provider before startup.
        application.register(self._route_provider)
        application.register(_FastapiProvider())
        application.register(HttpServiceProvider(application))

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

        self._asgi.add_exception_handler(
            AuthenticationError, self._access_error
        )
        self._asgi.add_exception_handler(AuthorizationError, self._access_error)
        self._asgi.add_exception_handler(RequestParsingError, self._input_error)
        self._asgi.add_exception_handler(
            ValidationError, self._validation_error
        )
        self._asgi.add_exception_handler(
            Exception,
            self._handle_exception,
        )

        _setup_dishka(self._native_container(), self._asgi)
        self._configured = True

    async def _dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Run the request with facade resolution bound to this kernel.

        Concurrent hosts keep independent application owners.
        """
        scope = cast("_AsyncContainer", request.state.dishka_container)
        token = self._request_scope.set(scope)
        try:
            with App.using(self._application):
                return await call_next(request)
        finally:
            self._request_scope.reset(token)

    async def _resolve_controller(self, controller: object) -> object:
        """Resolve a route controller from the active request graph.

        Unregistered controller classes retain constructor injection.
        """
        return await self._request_scope.get().get(controller)

    async def _input_error(
        self, _request: object, exception: Exception
    ) -> JSONResponse:
        """Render structured input errors as API bad requests.

        The response contains no echoed request contents.
        """
        return JSONResponse({"detail": str(exception)}, status_code=400)

    async def _validation_error(
        self, _request: object, exception: Exception
    ) -> JSONResponse:
        """Render expected schema failures with field messages.

        Rejected input values and native error metadata are omitted.
        """
        validation = cast("ValidationError", exception)
        return JSONResponse(
            {"message": str(validation), "errors": validation.errors()},
            status_code=422,
        )

    async def _access_error(
        self, _request: object, exception: Exception
    ) -> JSONResponse:
        """Render expected API access failures.

        Authentication failures include a bearer challenge.
        """
        unauthenticated = isinstance(exception, AuthenticationError)
        return JSONResponse(
            {"detail": str(exception)},
            status_code=401 if unauthenticated else 403,
            headers={"WWW-Authenticate": "Bearer"} if unauthenticated else None,
        )

    async def _handle_exception(
        self,
        _request: object,
        exception: Exception,
    ) -> JSONResponse:
        """Report unexpected failures and return a safe HTTP response.

        FastAPI retains its handling of expected HTTP and validation errors.
        """
        handler = cast(
            "ExceptionHandler",
            self._application.make(ExceptionHandler),
        )
        handler.report(exception)
        return JSONResponse(
            {"detail": "Internal Server Error"},
            status_code=500,
        )

    def _native_container(self) -> _AsyncContainer:
        """Get the current dependency graph for HTTP request scopes.

        Pre-startup registration can replace the graph after configuration.
        """
        app = self._application
        return app._native_container()  # type: ignore  # noqa: SLF001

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
