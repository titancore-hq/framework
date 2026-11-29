"""Represent one mutable-at-registration native route definition.

The owning router freezes definitions when it composes the ASGI matcher.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Self

from titanspan.contracts.http import MiddlewareDeclaration
from titanspan.routing.exceptions import InvalidRouteError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from titanspan.contracts.http import HttpMiddleware, MiddlewareItem
    from titanspan.contracts.routing import RouteAction
    from titanspan.contracts.validation import (
        AsyncValidationRule,
        ValidationRule,
    )

_PARAMETER_PATTERN = re.compile(
    r"\{([A-Za-z_][A-Za-z0-9_]*)(?::([^{}?]+))?(\?)?\}",
)
_INVALID_ROUTE_PATH = (
    "Route paths must be absolute and contain valid parameters."
)
_INVALID_OPTIONAL_PARAMETER = (
    "Only one optional parameter is supported as the final path segment."
)
_INVALID_CONSTRAINT = "Route constraints must be valid regular expressions."
_INVALID_METHOD_ERROR = "At least one valid HTTP method is required."
_INVALID_ROUTE_NAME_ERROR = "Route names must be non-empty tokens."
_INVALID_FINITE_CONSTRAINT_ERROR = "A finite route constraint needs values."
_INVALID_DEFAULT_PARAMETER_ERROR = "Route defaults must name path parameters."
_INVALID_DEFAULT_CONSTRAINT_ERROR = (
    "Route defaults must satisfy their parameter constraints."
)
_INVALID_DOMAIN_ERROR = "Route domains must be host names only."
_INVALID_STATUS_ERROR = "HTTP response status must be 100-599."
_INVALID_PROTOCOL_ERROR = "Route protocol must be HTTP or WebSocket."
_INVALID_RESPONSES_ERROR = "OpenAPI responses must use HTTP status codes."
_INVALID_INPUT_VALIDATION_ERROR = (
    "A route input must have one validation declaration."
)
_MIN_HTTP_STATUS = 100
_MAX_HTTP_STATUS = 599
_MAX_CONSTRAINT_LENGTH = 256


@dataclass(frozen=True, slots=True)
class ControllerMiddleware:
    """Declare middleware for selected controller methods.

    ``only`` includes named actions and ``except_`` excludes named actions.
    """

    middleware: MiddlewareItem
    only: tuple[str, ...] = ()
    except_: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RouteMetadata:
    """Collect non-callable metadata shared by a route declaration.

    Group defaults and fluent route updates use these explicit values.
    """

    name_prefix: str = ""
    middleware: tuple[MiddlewareItem, ...] = ()
    controller_middleware: tuple[MiddlewareItem, ...] = ()
    constraints: Mapping[str, str] = field(
        default_factory=lambda: dict[str, str]()
    )
    defaults: Mapping[str, object] = field(
        default_factory=lambda: dict[str, object]()
    )
    domain: str | None = None
    tags: tuple[str, ...] = ()
    summary: str | None = None
    description: str | None = None
    deprecated: bool = False
    status_code: int | None = None
    protocol: str = "http"


@dataclass(frozen=True, slots=True)
class _InputValidation:
    """Store one immutable validation policy for a typed route input.

    Pydantic parses the declared endpoint input. The Validation service then
    applies application rules to that typed value.
    """

    rules: tuple[ValidationRule, ...]
    async_rules: tuple[AsyncValidationRule, ...]
    stop_on_first_error: bool


class RouteDefinition:
    """Store one endpoint and its registration-time routing metadata.

    Fluent methods mutate the definition until its owning application starts.
    The router then rejects all further mutations.
    """

    def __init__(
        self,
        path: str,
        methods: Sequence[str],
        action: RouteAction | None,
        metadata: RouteMetadata,
        *,
        ensure_mutable: Callable[[], None],
        validate_name: Callable[[str, RouteDefinition], None],
    ) -> None:
        """Create a route record after validating its stable path fields.

        Args:
            path: Absolute route template such as /documents/{document}.
            methods: Explicit HTTP methods accepted by this route.
            action: Callable, invokable controller, or controller/method pair.
            metadata: Group-inherited and route-specific descriptive values.
            ensure_mutable: Guard owned by the containing Router.
            validate_name: Callback enforcing collection-wide name uniqueness.

        Raises:
            InvalidRouteError: If the path or method list is malformed.
        """
        self._path = _validate_path(path)
        self._methods = tuple(
            dict.fromkeys(method.upper() for method in methods)
        )
        if not self._methods or any(
            not method.isalpha() for method in self._methods
        ):
            raise InvalidRouteError(_INVALID_METHOD_ERROR)
        self._action = action
        protocol = metadata.protocol
        if protocol not in {"http", "websocket"}:
            raise InvalidRouteError(_INVALID_PROTOCOL_ERROR)
        self._protocol = protocol
        self._ensure_mutable = ensure_mutable
        self._validate_name = validate_name
        self._metadata = metadata
        self._name_prefix = metadata.name_prefix
        self._route_name: str | None = None
        self._middleware = list(metadata.middleware)
        self._controller_middleware = metadata.controller_middleware
        self._excluded_middleware: list[str | type[HttpMiddleware]] = []
        self._constraints = dict(metadata.constraints)
        self._defaults = dict(metadata.defaults)
        self._domain = metadata.domain
        self._tags = list(metadata.tags)
        self._summary = metadata.summary
        self._description = metadata.description
        self._deprecated = metadata.deprecated
        self._status_code = metadata.status_code
        self._response_model: object | None = None
        self._responses: dict[int, Mapping[str, object]] = {}
        self._input_validations: dict[str, _InputValidation] = {}
        for parameter, pattern in self._constraints.items():
            _validate_constraint(self._path, parameter, pattern)
        _validate_default_values(
            self._path,
            self._defaults,
            self._constraints,
        )

    @property
    def path(self) -> str:
        """Return the route path template.

        Returns:
            The absolute path registered with the owning router.
        """
        return self._path

    @property
    def methods(self) -> tuple[str, ...]:
        """Return accepted methods in their deterministic order.

        Returns:
            The uppercase HTTP methods registered for this path.
        """
        return self._methods

    @property
    def protocol(self) -> str:
        """Return the transport protocol used by this route.

        Returns:
            ``http`` or ``websocket`` according to the registration method.
        """
        return self._protocol

    @property
    def action(self) -> RouteAction | None:
        """Return the application callable or controller action.

        Returns:
            The endpoint action, or None while a decorator is being applied.
        """
        return self._action

    @property
    def route_name(self) -> str | None:
        """Return the route's unique name, if one was assigned.

        Returns:
            The group-prefixed route name or None.
        """
        return self._route_name

    @property
    def middleware_types(self) -> tuple[MiddlewareItem, ...]:
        """Return group, route, and controller declarations in order.

        Returns:
            Unique middleware declarations in their execution order.
        """
        return tuple(
            dict.fromkeys(
                (*self._middleware, *self._controller_middleware),
            ),
        )

    @property
    def excluded_middleware(self) -> tuple[str | type[HttpMiddleware], ...]:
        """Return middleware declarations excluded from this route.

        Returns:
            The route-local middleware exclusions.
        """
        return tuple(self._excluded_middleware)

    @property
    def constraints(self) -> Mapping[str, str]:
        """Return path constraints as a read-only view.

        Returns:
            Parameter names mapped to their compiled regex expressions.
        """
        return MappingProxyType(self._constraints)

    @property
    def default_values(self) -> Mapping[str, object]:
        """Return parameter defaults as a read-only view.

        Returns:
            Route parameter defaults configured during registration.
        """
        return MappingProxyType(self._defaults)

    @property
    def domain_name(self) -> str | None:
        """Return the exact host constraint when configured.

        Returns:
            A normalized host name or None for any host.
        """
        return self._domain

    @property
    def tag_values(self) -> tuple[str, ...]:
        """Return OpenAPI tags in registration order.

        Returns:
            The operation tag names.
        """
        return tuple(self._tags)

    @property
    def summary_text(self) -> str | None:
        """Return the OpenAPI summary, if configured.

        Returns:
            The operation summary or None.
        """
        return self._summary

    @property
    def description_text(self) -> str | None:
        """Return the OpenAPI description, if configured.

        Returns:
            The operation description or None.
        """
        return self._description

    @property
    def is_deprecated(self) -> bool:
        """Return whether the operation is marked deprecated.

        Returns:
            True when generated OpenAPI should flag this operation.
        """
        return self._deprecated

    @property
    def response_status(self) -> int | None:
        """Return the optional default response status.

        Returns:
            The configured status code or None.
        """
        return self._status_code

    @property
    def response_model_type(self) -> object | None:
        """Return the optional FastAPI response schema declaration.

        Returns:
            The response model passed to the native ASGI adapter.
        """
        return self._response_model

    @property
    def response_metadata(self) -> Mapping[int, Mapping[str, object]]:
        """Return HTTP response metadata for generated OpenAPI operations.

        Returns:
            A read-only mapping copied from route registration.
        """
        return MappingProxyType(self._responses)

    @property
    def input_validations(self) -> Mapping[str, _InputValidation]:
        """Return immutable policies for endpoint input parameters.

        Returns:
            Parameter names mapped to application validation policies.
        """
        return MappingProxyType(self._input_validations)

    def name(self, value: str) -> Self:
        """Assign a unique name, applying any inherited group prefix.

        Args:
            value: Non-empty application route name.

        Returns:
            This definition for further fluent configuration.

        Raises:
            InvalidRouteError: If the name is empty or contains whitespace.
        """
        self._ensure_mutable()
        if not value or any(character.isspace() for character in value):
            raise InvalidRouteError(_INVALID_ROUTE_NAME_ERROR)
        candidate = f"{self._name_prefix}{value}"
        self._validate_name(candidate, self)
        self._route_name = candidate
        return self

    def middleware(
        self,
        values: (MiddlewareItem | Sequence[MiddlewareItem]),
    ) -> Self:
        """Append route middleware while preserving declared order.

        Args:
            values: Middleware alias, class, or ordered sequence of either.

        Returns:
            This definition for further fluent configuration.
        """
        self._ensure_mutable()
        additions = (
            (values,)
            if isinstance(values, (str, type, MiddlewareDeclaration))
            else values
        )
        for item in additions:
            if item not in self._middleware:
                self._middleware.append(item)
        return self

    def without_middleware(
        self,
        values: (
            str | type[HttpMiddleware] | Sequence[str | type[HttpMiddleware]]
        ),
    ) -> Self:
        """Record route-local exclusions for explicitly named middleware.

        Args:
            values: Middleware alias, class, or ordered sequence of either.

        Returns:
            This definition for further fluent configuration.
        """
        self._ensure_mutable()
        exclusions = (values,) if isinstance(values, (str, type)) else values
        for item in exclusions:
            if item not in self._excluded_middleware:
                self._excluded_middleware.append(item)
        return self

    def where(self, parameter: str, pattern: str) -> Self:
        """Constrain one path parameter with a trusted regular expression.

        Args:
            parameter: Name present in this path template.
            pattern: Python regular expression matched against one segment.

        Returns:
            This definition for further fluent configuration.

        Raises:
            InvalidRouteError: If the parameter or expression is invalid.
        """
        self._ensure_mutable()
        _validate_constraint(self._path, parameter, pattern)
        candidate = dict(self._constraints)
        candidate[parameter] = pattern
        _validate_default_values(self._path, self._defaults, candidate)
        self._constraints[parameter] = pattern
        return self

    def where_number(self, parameter: str) -> Self:
        """Restrict a path parameter to decimal digits.

        Args:
            parameter: Name present in this path template.

        Returns:
            This definition for further fluent configuration.
        """
        return self.where(parameter, r"[0-9]+")

    def where_alpha(self, parameter: str) -> Self:
        """Restrict a path parameter to ASCII letters.

        Args:
            parameter: Name present in this path template.

        Returns:
            This definition for further fluent configuration.
        """
        return self.where(parameter, r"[A-Za-z]+")

    def where_alpha_numeric(self, parameter: str) -> Self:
        """Restrict a path parameter to ASCII letters and digits.

        Args:
            parameter: Name present in this path template.

        Returns:
            This definition for further fluent configuration.
        """
        return self.where(parameter, r"[A-Za-z0-9]+")

    def where_uuid(self, parameter: str) -> Self:
        """Restrict a path parameter to a canonical UUID spelling.

        Args:
            parameter: Name present in this path template.

        Returns:
            This definition for further fluent configuration.
        """
        return self.where(
            parameter,
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{12}",
        )

    def where_in(self, parameter: str, values: Sequence[str]) -> Self:
        """Restrict a path parameter to a finite set of literal values.

        Args:
            parameter: Name present in this path template.
            values: Non-empty values accepted by the route.

        Returns:
            This definition for further fluent configuration.

        Raises:
            InvalidRouteError: If no values were supplied.
        """
        if not values:
            raise InvalidRouteError(_INVALID_FINITE_CONSTRAINT_ERROR)
        return self.where(
            parameter,
            "(?:" + "|".join(re.escape(value) for value in values) + ")",
        )

    def defaults(self, values: Mapping[str, object]) -> Self:
        """Set metadata defaults for path parameters.

        Args:
            values: Parameter names and their application-owned defaults.

        Returns:
            This definition for further fluent configuration.

        Raises:
            InvalidRouteError: If a default names no route parameter.
        """
        self._ensure_mutable()
        unknown = set(values).difference(_path_parameters(self._path))
        if unknown:
            raise InvalidRouteError(_INVALID_DEFAULT_PARAMETER_ERROR)
        candidate = dict(self._defaults)
        candidate.update(values)
        _validate_default_values(self._path, candidate, self._constraints)
        self._defaults = candidate
        return self

    def domain(self, value: str) -> Self:
        """Restrict matching to one configured host name.

        Args:
            value: Host name without a scheme, port, or wildcard.

        Returns:
            This definition for further fluent configuration.

        Raises:
            InvalidRouteError: If the host value is not a simple host name.
        """
        self._ensure_mutable()
        candidate = value.lower().rstrip(".")
        if (
            not candidate
            or "/" in candidate
            or "://" in candidate
            or ":" in candidate
        ):
            raise InvalidRouteError(_INVALID_DOMAIN_ERROR)
        self._domain = candidate
        return self

    def tags(self, values: Sequence[str]) -> Self:
        """Set OpenAPI tags for the operation.

        Args:
            values: Ordered tag names.

        Returns:
            This definition for further fluent configuration.
        """
        self._ensure_mutable()
        self._tags = list(dict.fromkeys(values))
        return self

    def summary(self, value: str) -> Self:
        """Set the operation summary exposed in generated OpenAPI.

        Args:
            value: Short operation summary.

        Returns:
            This definition for further fluent configuration.
        """
        self._ensure_mutable()
        self._summary = value
        return self

    def description(self, value: str) -> Self:
        """Set the operation description exposed in generated OpenAPI.

        Args:
            value: Detailed operation description.

        Returns:
            This definition for further fluent configuration.
        """
        self._ensure_mutable()
        self._description = value
        return self

    def deprecated(self, value: bool = True) -> Self:
        """Mark or unmark the operation as deprecated for API clients.

        Args:
            value: Whether generated OpenAPI should mark the operation old.

        Returns:
            This definition for further fluent configuration.
        """
        self._ensure_mutable()
        self._deprecated = value
        return self

    def status_code(self, value: int) -> Self:
        """Set a default HTTP status returned by this route.

        Args:
            value: Status code between 100 and 599.

        Returns:
            This definition for further fluent configuration.

        Raises:
            InvalidRouteError: If the status is outside the HTTP range.
        """
        self._ensure_mutable()
        if not _MIN_HTTP_STATUS <= value <= _MAX_HTTP_STATUS:
            raise InvalidRouteError(_INVALID_STATUS_ERROR)
        self._status_code = value
        return self

    def response_model(self, value: object) -> Self:
        """Declare a response schema delegated to FastAPI and Pydantic.

        Args:
            value: Pydantic model or another supported FastAPI response type.

        Returns:
            This definition for further fluent configuration.
        """
        self._ensure_mutable()
        self._response_model = value
        return self

    def validate_input(
        self,
        parameter: str,
        *,
        rules: Sequence[ValidationRule] = (),
        async_rules: Sequence[AsyncValidationRule] = (),
        stop_on_first_error: bool = False,
    ) -> Self:
        """Apply application rules to one typed HTTP input.

        The endpoint annotation remains the input schema used by FastAPI and
        Pydantic. This declaration adds reusable application rules after that
        schema has succeeded.

        Args:
            parameter: Endpoint parameter that receives validated input.
            rules: Ordered synchronous application checks.
            async_rules: Ordered asynchronous application checks.
            stop_on_first_error: Stop rule execution after its first failure.

        Returns:
            This route definition for further fluent configuration.

        Raises:
            InvalidRouteError: If the declaration is invalid or repeated.
        """
        self._ensure_mutable()
        if not parameter.isidentifier() or parameter in self._input_validations:
            raise InvalidRouteError(_INVALID_INPUT_VALIDATION_ERROR)
        self._input_validations[parameter] = _InputValidation(
            rules=tuple(rules),
            async_rules=tuple(async_rules),
            stop_on_first_error=stop_on_first_error,
        )
        return self

    def responses(
        self,
        values: Mapping[int, Mapping[str, object]],
    ) -> Self:
        """Add response descriptions and schemas to generated OpenAPI.

        Args:
            values: HTTP status codes mapped to FastAPI response metadata.

        Returns:
            This definition for further fluent configuration.

        Raises:
            InvalidRouteError: If a status code is outside the HTTP range.
        """
        self._ensure_mutable()
        if any(
            not _MIN_HTTP_STATUS <= status <= _MAX_HTTP_STATUS
            for status in values
        ):
            raise InvalidRouteError(_INVALID_RESPONSES_ERROR)
        self._responses = {
            status: MappingProxyType(dict(metadata))
            for status, metadata in values.items()
        }
        return self

    def set_action(self, action: RouteAction) -> Self:
        """Attach the callable supplied by a decorator registration.

        Args:
            action: Callable or controller action registered by the decorator.
        """
        self._ensure_mutable()
        self._action = action
        return self

    def _set_path(
        self,
        path: str,
        parameter_names: Mapping[str, str | None],
    ) -> None:
        """Replace a resource path and remap its parameter metadata.

        Args:
            path: New path template produced by the resource registrar.
            parameter_names: Previous names mapped to their replacements.

        Raises:
            InvalidRouteError: If the new path invalidates route metadata.
        """
        self._ensure_mutable()
        normalized_path = _validate_path(path)
        constraints = {
            replacement: pattern
            for name, pattern in self._constraints.items()
            if (replacement := parameter_names.get(name, name)) is not None
        }
        defaults = {
            replacement: value
            for name, value in self._defaults.items()
            if (replacement := parameter_names.get(name, name)) is not None
        }
        for parameter, pattern in constraints.items():
            _validate_constraint(normalized_path, parameter, pattern)
        _validate_default_values(
            normalized_path,
            defaults,
            constraints,
        )
        self._path = normalized_path
        self._constraints = constraints
        self._defaults = defaults


def _validate_path(path: str) -> str:
    """Normalize and verify an absolute path template.

    Args:
        path: Caller-provided path string.

    Returns:
        The canonical path beginning with one slash.

    Raises:
        InvalidRouteError: If braces are unbalanced or path is not absolute.
    """
    if not path.startswith("/") or "//" in path or "#" in path:
        raise InvalidRouteError(_INVALID_ROUTE_PATH)
    if path.count("{") != path.count("}"):
        raise InvalidRouteError(_INVALID_ROUTE_PATH)
    matches = tuple(_PARAMETER_PATTERN.finditer(path))
    optional = tuple(match for match in matches if match.group(3) == "?")
    if optional and (
        len(optional) != 1
        or optional[0].end() != len(path)
        or optional[0].start() == 0
        or path[optional[0].start() - 1] != "/"
    ):
        raise InvalidRouteError(_INVALID_OPTIONAL_PARAMETER)
    for segment in re.findall(r"\{([^{}]*)\}", path):
        name = segment.removesuffix("?").split(":", maxsplit=1)[0]
        if not name.isidentifier():
            raise InvalidRouteError(_INVALID_ROUTE_PATH)
    remainder = _PARAMETER_PATTERN.sub("", path)
    if "{" in remainder or "}" in remainder or "?" in remainder:
        raise InvalidRouteError(_INVALID_ROUTE_PATH)
    return path if path == "/" else path.rstrip("/")


def _validate_constraint(path: str, parameter: str, pattern: str) -> None:
    """Validate a parameter name and compile its regex expression.

    Args:
        path: Route path template containing the parameter.
        parameter: Parameter name selected for the expression.
        pattern: Python regular expression supplied by the application.

    Raises:
        InvalidRouteError: If the target is missing or expression is invalid.
    """
    if (
        parameter not in _path_parameters(path)
        or len(pattern) > _MAX_CONSTRAINT_LENGTH
    ):
        raise InvalidRouteError(_INVALID_CONSTRAINT)
    try:
        re.compile(pattern)
    except re.error as error:
        raise InvalidRouteError(_INVALID_CONSTRAINT) from error


def _validate_default_values(
    path: str,
    defaults: Mapping[str, object],
    constraints: Mapping[str, str],
) -> None:
    """Check route defaults against existing path names and constraints.

    Args:
        path: Validated native route template.
        defaults: Parameter values inherited or declared by the route.
        constraints: Parameter expressions applied during matching.

    Raises:
        InvalidRouteError: If a default names no parameter or violates a rule.
    """
    if set(defaults).difference(_path_parameters(path)):
        raise InvalidRouteError(_INVALID_DEFAULT_PARAMETER_ERROR)
    for parameter, value in defaults.items():
        pattern = constraints.get(parameter)
        if (
            pattern is not None
            and value is not None
            and re.fullmatch(pattern, str(value)) is None
        ):
            raise InvalidRouteError(_INVALID_DEFAULT_CONSTRAINT_ERROR)


def _path_parameters(path: str) -> tuple[str, ...]:
    """Extract ordered parameter names from a route path template.

    Args:
        path: Validated route template.

    Returns:
        Parameter names in path appearance order.
    """
    return tuple(match.group(1) for match in _PARAMETER_PATTERN.finditer(path))


__all__ = ["RouteDefinition", "RouteMetadata"]
