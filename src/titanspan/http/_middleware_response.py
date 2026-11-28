"""Adapt backend responses for the native middleware contract.

This boundary preserves response streaming and backend-owned serialization.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from starlette.responses import Response as StarletteResponse

from titanspan.contracts.http import AsgiResponse, CookieOptions, HttpResponse
from titanspan.contracts.http.cookies import DEFAULT_COOKIE_OPTIONS
from titanspan.http._headers import validate_header
from titanspan.http.response import validate_cookie

if TYPE_CHECKING:
    from collections.abc import Mapping

_INVALID_MIDDLEWARE_RESPONSE_ERROR = (
    "Middleware responses must be native, FastAPI, or Starlette responses."
)


class NativeHttpResponseAdapter:
    """Expose an ASGI response through native middleware methods.

    The original response retains status, headers, and stream ownership.
    """

    def __init__(self, response: StarletteResponse) -> None:
        """Retain the response returned by an ASGI integration.

        Args:
            response: FastAPI or Starlette response.
        """
        self._response = response

    @property
    def status_code(self) -> int:
        """Return the backend response status code.

        Returns:
            Status selected by the FastAPI or Starlette response.
        """
        return self._response.status_code

    @property
    def headers(self) -> Mapping[str, str]:
        """Expose headers for native middleware inspection.

        Returns:
            Current response fields without reading its body stream.
        """
        return self._response.headers

    def with_header(self, name: str, value: str) -> Self:
        """Set a validated response header without buffering its body.

        Args:
            name: HTTP header token name.
            value: Single-line header value.

        Returns:
            This adapter for fluent middleware composition.

        Raises:
            ValueError: If the name or value is malformed.
        """
        validate_header(name, value)
        self._response.headers[name] = value
        return self

    def with_cookie(
        self,
        name: str,
        value: str,
        *,
        options: CookieOptions = DEFAULT_COOKIE_OPTIONS,
    ) -> Self:
        """Append a validated cookie through the response backend.

        Args:
            name: Cookie name.
            value: Cookie value.
            options: Secure attributes for the cookie.

        Returns:
            This response adapter.

        Raises:
            ValueError: If any cookie field is malformed.
        """
        validate_cookie(name, value, options)
        self._response.set_cookie(
            name,
            value,
            max_age=options.max_age,
            path=options.path,
            domain=options.domain,
            secure=options.secure,
            httponly=options.http_only,
            samesite=options.same_site,
        )
        return self

    def without_cookie(
        self,
        name: str,
        *,
        options: CookieOptions = DEFAULT_COOKIE_OPTIONS,
    ) -> Self:
        """Expire a validated cookie through the response backend.

        Args:
            name: Cookie name to expire.
            options: Attributes matching the original cookie scope.

        Returns:
            This response adapter.

        Raises:
            ValueError: If the cookie name or attributes are malformed.
        """
        validate_cookie(name, "", options)
        self._response.delete_cookie(
            name,
            path=options.path,
            domain=options.domain,
            secure=options.secure,
            httponly=options.http_only,
            samesite=options.same_site,
        )
        return self

    def asgi_response(self) -> StarletteResponse:
        """Return the original response without buffering.

        Returns:
            The same response object, retaining its stream and backend state.
        """
        return self._response

    _response: StarletteResponse


def adapt_middleware_response(
    response: HttpResponse | AsgiResponse,
) -> HttpResponse:
    """Normalize backend responses before native middleware continues.

    Args:
        response: Native or callable ASGI response from one middleware.

    Returns:
        A native response contract suitable for the next middleware.
    """
    if isinstance(response, StarletteResponse):
        return NativeHttpResponseAdapter(response)
    if isinstance(response, HttpResponse):
        return response
    raise TypeError(_INVALID_MIDDLEWARE_RESPONSE_ERROR)
