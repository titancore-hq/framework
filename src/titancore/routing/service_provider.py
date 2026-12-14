"""Provide the application router and API route discovery.

The provider owns one router for the lifetime of an application.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from titancore.container import Provider, Scope, provide
from titancore.routing.discovery import discover_api_routes
from titancore.routing.router import Router

if TYPE_CHECKING:
    from pathlib import Path

    from titancore.contracts.routing import Router as RouterContract


class RoutingServiceProvider(Provider):
    """Register one application router through the application container.

    The HTTP kernel asks this provider to discover ``routes/api.py`` before it
    compiles the route catalog into FastAPI.
    """

    def __init__(self) -> None:
        """Create an empty route provider.

        The kernel supplies the application root when it loads the
        conventional API route file.
        """
        super().__init__()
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

    def use_router(self, router: RouterContract) -> None:
        """Use a builder-supplied router instead of route discovery.

        Args:
            router: Router supplied through application routing builder
                configuration.
        """
        self._router = cast("Router", router)
        self._loaded = True

    def load_api_routes(
        self, base_path: Path, source: Path | None = None
    ) -> Router:
        """Discover and register the conventional API route file.

        Args:
            base_path: Trusted application root containing ``routes``.
            source: Custom routes file path, or ``None`` for the
                conventional ``routes/api.py`` location.

        Returns:
            The application router after route declarations are loaded.
        """
        if not self._loaded:
            discover_api_routes(base_path, self._router, source)
            self._loaded = True

        return self._router


__all__ = ["RoutingServiceProvider"]
