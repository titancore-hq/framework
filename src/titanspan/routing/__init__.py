"""Expose the small framework-shaped route declaration API.

FastAPI remains the HTTP matching implementation underneath this boundary.
"""

from titanspan.routing.exceptions import (
    DuplicateRouteError,
    RouteCompilationError,
    RouteDiscoveryError,
    RouteRegistrationError,
    RouterFrozenError,
    RoutingError,
)
from titanspan.routing.fastapi_compiler import install_routes
from titanspan.routing.group import RouteGroupBuilder
from titanspan.routing.route import RouteDefinition
from titanspan.routing.router import Router
from titanspan.routing.service_provider import (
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
