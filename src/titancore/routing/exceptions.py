"""Define routing exceptions and their user-facing validation messages.

Keeping these values together gives route declaration, discovery, and
compilation code one small error vocabulary.
"""


class RoutingError(Exception):
    """Describe a failure in the application routing boundary.

    Concrete routing errors refine this type by lifecycle responsibility.
    """


class RouteRegistrationError(RoutingError, ValueError):
    """Describe invalid route declaration metadata.

    It remains a ``ValueError`` for callers that use standard exceptions.
    """


class DuplicateRouteError(RouteRegistrationError):
    """Describe a method and path already registered by the router.

    Duplicate names and method-path pairs share this declaration boundary.
    """


class RouterFrozenError(RoutingError, RuntimeError):
    """Describe an attempted declaration after route compilation.

    A running HTTP host keeps its route catalog immutable.
    """


class RouteCompilationError(RoutingError, TypeError):
    """Describe an unsupported endpoint or middleware compilation value.

    It remains a ``TypeError`` for standard caller handling.
    """


class RouteDiscoveryError(RoutingError, RuntimeError):
    """Describe a failure while loading an application route file.

    The error retains the source file context supplied by discovery.
    """


ROUTE_METHODS_ERROR = "A route needs at least one HTTP method."
ROUTE_NAME_ERROR = "Route names cannot be empty."
ROUTE_PATH_ERROR = "Route paths must be non-empty paths."
INCOMPLETE_ROUTE_ERROR = "Every route needs an endpoint."
FROZEN_ROUTER_ERROR = "The router is frozen after compilation."
DUPLICATE_ROUTE_ERROR = "A route is already registered for this path."
DUPLICATE_ROUTE_NAME_ERROR = "A route is already registered with this name."
INVALID_COMPILED_ROUTE_ERROR = "Route compilation produced an invalid route."
INVALID_ACTION_ERROR = "Route actions must be callable."
INVALID_CONTROLLER_ERROR = "Controller actions need a resolver and method name."
INVALID_METHOD_NAME_ERROR = "Controller method names must be text."
INVALID_CONTROLLER_ACTION_ERROR = (
    "Controller actions must name a callable method."
)
INVALID_MIDDLEWARE_ERROR = "Route middleware must be callable."
INVALID_RESPONSE_ERROR = "Route middleware must return a Response."
NO_ACTIVE_ROUTER_ERROR = "Route calls need an active router."
ROUTE_LOAD_ERROR = "Unable to load route file: "
ROUTE_REGISTER_ERROR = "Unable to register routes from "
INVALID_HOOK_ERROR = "register_routes must be callable."
ASYNC_HOOK_ERROR = "register_routes must be synchronous."


__all__ = [
    "ASYNC_HOOK_ERROR",
    "DUPLICATE_ROUTE_ERROR",
    "DUPLICATE_ROUTE_NAME_ERROR",
    "FROZEN_ROUTER_ERROR",
    "INCOMPLETE_ROUTE_ERROR",
    "INVALID_ACTION_ERROR",
    "INVALID_COMPILED_ROUTE_ERROR",
    "INVALID_CONTROLLER_ACTION_ERROR",
    "INVALID_CONTROLLER_ERROR",
    "INVALID_HOOK_ERROR",
    "INVALID_METHOD_NAME_ERROR",
    "INVALID_MIDDLEWARE_ERROR",
    "INVALID_RESPONSE_ERROR",
    "NO_ACTIVE_ROUTER_ERROR",
    "ROUTE_LOAD_ERROR",
    "ROUTE_METHODS_ERROR",
    "ROUTE_NAME_ERROR",
    "ROUTE_PATH_ERROR",
    "ROUTE_REGISTER_ERROR",
    "DuplicateRouteError",
    "RouteCompilationError",
    "RouteDiscoveryError",
    "RouteRegistrationError",
    "RouterFrozenError",
    "RoutingError",
]
