"""Expose native HTTP middleware and supported Starlette adapters.

Titanspan owns response policy while Starlette handles ASGI protocol details.
"""

from fnmatch import fnmatchcase
from hashlib import sha256
from hmac import compare_digest, new
from http import HTTPStatus
from time import time

from titanspan.contracts.http import (
    CookieOptions,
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
from titanspan.http.maintenance import MaintenanceMode, MaintenanceState
from titanspan.http.response import (
    JsonResponse,
    RedirectResponse,
    Response,
)

_BODY_LIMIT_MESSAGE = "Request body exceeds the configured size limit."
_INVALID_CONTENT_LENGTH_MESSAGE = "Content-Length must contain ASCII digits."
_MAINTENANCE_DETAIL = "The application is temporarily unavailable."
_MAINTENANCE_COOKIE_NAME = "titanspan_maintenance"
_MAINTENANCE_COOKIE_TTL_SECONDS = 12 * 60 * 60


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
    """Apply application maintenance state before route dispatch.

    Path exceptions and configured response guidance remain app-scoped.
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
        mode = await self._state.current(
            default=MaintenanceMode(
                enabled=server.maintenance_enabled,
                retry_after=(
                    None
                    if server.maintenance_retry_after is None
                    else str(server.maintenance_retry_after)
                ),
                refresh=server.maintenance_refresh,
            ),
        )
        if not mode.enabled or any(
            fnmatchcase(request.path, pattern)
            for pattern in server.maintenance_exceptions
        ):
            return await next_handler(request)

        if mode.secret is not None:
            if request.path.lstrip("/") == mode.secret:
                expires_at = int(time()) + _MAINTENANCE_COOKIE_TTL_SECONDS
                response = RedirectResponse("/", status=HTTPStatus.FOUND)
                response.with_cookie(
                    _MAINTENANCE_COOKIE_NAME,
                    _maintenance_cookie_value(mode.secret, expires_at),
                    options=CookieOptions(
                        max_age=_MAINTENANCE_COOKIE_TTL_SECONDS,
                        secure=True,
                        http_only=True,
                        same_site="lax",
                    ),
                )
                return response
            cookie = request.cookie(_MAINTENANCE_COOKIE_NAME)
            if _valid_maintenance_cookie(cookie, mode.secret):
                return await next_handler(request)

        redirect_path = mode.redirect
        request_path = request.path.rstrip("/") or "/"
        redirect_target_path = (
            None if redirect_path is None else redirect_path.partition("?")[0]
        )
        if (
            redirect_path is not None
            and not request.expects_json()
            and request_path != redirect_target_path
        ):
            return RedirectResponse(
                redirect_path,
                status=HTTPStatus.FOUND,
            )

        if mode.status in _BODYLESS_STATUSES:
            response = Response(None, status=mode.status)
        else:
            response = JsonResponse(
                {"detail": _MAINTENANCE_DETAIL},
                status=mode.status,
            )
        if mode.retry_after is not None:
            response.with_header("Retry-After", mode.retry_after)
        if mode.refresh is not None:
            response.with_header("Refresh", str(mode.refresh))
        return response

    _configuration: HttpConfiguration
    _state: MaintenanceState


def _maintenance_cookie_value(secret: str, expires_at: int) -> str:
    """Sign a time-limited maintenance bypass cookie.

    Args:
        secret: Application operator's URL-safe bypass phrase.
        expires_at: Unix timestamp when this cookie stops granting access.

    Returns:
        The expiry and HMAC signature encoded as a cookie-safe value.
    """
    timestamp = str(expires_at)
    signature = new(
        secret.encode("utf-8"),
        timestamp.encode("ascii"),
        sha256,
    ).hexdigest()
    return f"{timestamp}.{signature}"


def _valid_maintenance_cookie(value: str | None, secret: str) -> bool:
    """Check a maintenance bypass cookie without timing-sensitive equality.

    Args:
        value: Untrusted cookie value supplied by the requesting client.
        secret: Active application bypass phrase.

    Returns:
        Whether the signature is valid and the cookie has not expired.
    """
    if value is None:
        return False
    try:
        timestamp, signature = value.split(".", maxsplit=1)
        if not timestamp.isascii() or not timestamp.isdecimal():
            return False
        expires_at = int(timestamp)
    except (ValueError, OverflowError):
        return False
    if expires_at <= int(time()):
        return False
    if len(signature) != sha256().digest_size * 2:
        return False
    expected = _maintenance_cookie_value(secret, expires_at).split(".")[1]
    return compare_digest(
        signature.encode("utf-8"),
        expected.encode("ascii"),
    )


_BODYLESS_STATUSES = frozenset(
    {
        HTTPStatus.NO_CONTENT,
        HTTPStatus.RESET_CONTENT,
        HTTPStatus.NOT_MODIFIED,
    }
)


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
