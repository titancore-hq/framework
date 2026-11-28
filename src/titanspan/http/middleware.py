"""Expose native HTTP middleware and supported Starlette adapters.

Titanspan owns response policy while Starlette handles ASGI protocol details.
"""

from fnmatch import fnmatchcase
from http import HTTPStatus

from titanspan.contracts.http import (
    HttpRequest,
    HttpResponse,
    RequestHandler,
)
from titanspan.http._backends.middleware import (
    CorsMiddleware,
    HttpsRedirectMiddleware,
    PathEncodingMiddleware,
    TrustedHostMiddleware,
    TrustedProxyMiddleware,
)
from titanspan.http.configuration import HttpConfiguration
from titanspan.http.exceptions import (
    RequestBodyTooLargeError,
    RequestInputError,
)
from titanspan.http.maintenance import MaintenanceState
from titanspan.http.response import JsonResponse

_BODY_LIMIT_MESSAGE = "Request body exceeds the configured size limit."
_INVALID_CONTENT_LENGTH_MESSAGE = "Content-Length must contain ASCII digits."
_MAINTENANCE_DETAIL = "The application is temporarily unavailable."


class SecurityHeadersMiddleware:
    """Apply configured secure defaults to native HTTP responses.

    Explicit response headers take precedence over application defaults.
    """

    def __init__(self, configuration: HttpConfiguration) -> None:
        """Capture immutable headers owned by one application.

        Args:
            configuration: Validated configuration for the active application.
        """
        self._headers = configuration.server.security_headers

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Add missing security headers after downstream response handling.

        Args:
            request: Request scoped to the active ASGI invocation.
            next_handler: Remaining native middleware and route dispatch.

        Returns:
            The downstream response with configured default headers.
        """
        response = await next_handler(request)
        existing = {name.casefold() for name in response.headers}
        for name, value in self._headers:
            if name.casefold() not in existing:
                response.with_header(name, value)
        return response

    _headers: tuple[tuple[str, str], ...]


class RequestSizeLimitMiddleware:
    """Reject declared oversized requests before route execution.

    Streaming request bodies remain bounded by the ASGI receive boundary.
    """

    def __init__(self, configuration: HttpConfiguration) -> None:
        """Capture the validated request byte limit for one application.

        Args:
            configuration: Immutable settings owned by the active app.
        """
        self._max_body_size = configuration.server.max_body_size

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Reject an excessive Content-Length before calling downstream.

        Args:
            request: Request scoped to the active ASGI invocation.
            next_handler: Remaining middleware and route dispatch.

        Returns:
            The downstream response when the declared size is acceptable.

        Raises:
            RequestBodyTooLargeError: If the declared size exceeds policy.
            RequestInputError: If the declared size is malformed.
        """
        content_length = request.header("content-length")
        if content_length is not None:
            normalized = content_length.strip()
            if not normalized.isascii() or not normalized.isdecimal():
                raise RequestInputError(_INVALID_CONTENT_LENGTH_MESSAGE)
            normalized = normalized.lstrip("0") or "0"
            limit = str(self._max_body_size)
            if len(normalized) > len(limit) or (
                len(normalized) == len(limit) and normalized > limit
            ):
                raise RequestBodyTooLargeError(_BODY_LIMIT_MESSAGE)
        return await next_handler(request)

    _max_body_size: int


class MaintenanceModeMiddleware:
    """Return a temporary unavailable response for non-exempt paths.

    Path exceptions, retry guidance, and refresh timing are app-scoped.
    """

    def __init__(
        self,
        configuration: HttpConfiguration,
        state: MaintenanceState,
    ) -> None:
        """Capture the policy and application-owned runtime state.

        Args:
            configuration: Validated settings owned by the active app.
            state: Persisted state shared with that app's Console commands.
        """
        self._configuration = configuration
        self._state = state

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Short-circuit non-exempt routes while maintenance is enabled.

        Args:
            request: Request scoped to the active ASGI invocation.
            next_handler: Remaining middleware and route dispatch.

        Returns:
            A 503 response or the downstream response for an exempt route.
        """
        server = self._configuration.server
        enabled = await self._state.is_enabled(
            default=server.maintenance_enabled,
        )
        if not enabled or any(
            fnmatchcase(request.path, pattern)
            for pattern in server.maintenance_exceptions
        ):
            return await next_handler(request)

        response = JsonResponse(
            {"detail": _MAINTENANCE_DETAIL},
            status=HTTPStatus.SERVICE_UNAVAILABLE,
        )
        if server.maintenance_retry_after is not None:
            response.with_header(
                "Retry-After",
                str(server.maintenance_retry_after),
            )
        if server.maintenance_refresh is not None:
            response.with_header("Refresh", str(server.maintenance_refresh))
        return response

    _configuration: HttpConfiguration
    _state: MaintenanceState


__all__ = [
    "CorsMiddleware",
    "HttpsRedirectMiddleware",
    "MaintenanceModeMiddleware",
    "PathEncodingMiddleware",
    "RequestSizeLimitMiddleware",
    "SecurityHeadersMiddleware",
    "TrustedHostMiddleware",
    "TrustedProxyMiddleware",
]
