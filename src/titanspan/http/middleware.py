"""Expose native HTTP middleware and supported Starlette adapters.

Titanspan owns response policy while Starlette handles ASGI protocol details.
"""

from titanspan.contracts.http import HttpRequest, HttpResponse, RequestHandler
from titanspan.http._backends.middleware import (
    CorsMiddleware,
    HttpsRedirectMiddleware,
    TrustedHostMiddleware,
)
from titanspan.http.configuration import HttpConfiguration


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


__all__ = [
    "CorsMiddleware",
    "HttpsRedirectMiddleware",
    "SecurityHeadersMiddleware",
    "TrustedHostMiddleware",
]
