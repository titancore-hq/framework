"""Provide the application router and API route discovery.

The provider owns one router for the lifetime of an application.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titanspan.container import Provider, Scope, provide
from titanspan.routing.discovery import discover_api_routes
from titanspan.routing.router import Router

if TYPE_CHECKING:
    from pathlib import Path


class RoutingServiceProvider(Provider):
    """Register one application router through the application container.

    The HTTP kernel asks this provider to discover ``routes/api.py`` before it
    compiles the route catalog into FastAPI.
    """

    def __init__(self, base_path: Path) -> None:
        """Create a route provider rooted at the application path.

        Args:
            base_path: Trusted application root containing ``routes``.
        """
        super().__init__()
        self._base_path = base_path
        self._router = Router()
        self._loaded = False

    @property
    def router(self) -> Router:
        """Return the provider-owned router instance.

        The same object is exposed through the application scope.
        """
        return self._router

    @provide(scope=Scope.APP)
    def provide_router(self) -> Router:
        """Provide the application router through the container.

        Route metadata is registered before application startup.
        """
        return self._router

    def load_api_routes(self) -> Router:
        """Discover and register the conventional API route file.

        Returns:
            The application router after route declarations are loaded.
        """
        if not self._loaded:
            discover_api_routes(self._base_path, self._router)
            self._loaded = True

        return self._router


__all__ = ["RoutingServiceProvider"]
