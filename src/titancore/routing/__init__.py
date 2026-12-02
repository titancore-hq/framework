"""Expose the small framework-shaped route declaration API.

FastAPI remains the HTTP matching implementation underneath this boundary.
"""

from titancore.routing.exceptions import (
    DuplicateRouteError,
    RouteCompilationError,
    RouteDiscoveryError,
    RouteRegistrationError,
    RouterFrozenError,
    RoutingError,
)
from titancore.routing.fastapi_compiler import install_routes
from titancore.routing.group import RouteGroupBuilder
from titancore.routing.route import RouteDefinition
from titancore.routing.router import Router
from titancore.routing.service_provider import (
    RoutingServiceProvider,
)

__all__ = [
    "DuplicateRouteError",
    "RouteCompilationError",
    "RouteDefinition",
    "RouteDiscoveryError",
    "RouteGroupBuilder",
    "RouteRegistrationError",
    "Router",
    "RouterFrozenError",
    "RoutingError",
    "RoutingServiceProvider",
    "install_routes",
]
