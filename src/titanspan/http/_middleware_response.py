"""Adapt backend responses for the native middleware contract.

This boundary preserves response streaming and backend-owned serialization.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING, Self

from anyio import CancelScope
from starlette.responses import (
    Response as StarletteResponse,
)
from starlette.responses import (
    StreamingResponse as StarletteStreamingResponse,
)

from titanspan.contracts.http import CookieOptions, HttpResponse
from titanspan.contracts.http.cookies import DEFAULT_COOKIE_OPTIONS
from titanspan.http._headers import validate_header
from titanspan.http.response import validate_cookie

if TYPE_CHECKING:
    from starlette.datastructures import MutableHeaders
    from starlette.types import Receive, Scope, Send

_INVALID_MIDDLEWARE_RESPONSE_ERROR = (
    "Middleware responses must be native, FastAPI, or Starlette responses."
)


class NativeHttpResponseAdapter(StarletteResponse):
    """Expose an ASGI response through native middleware methods.

    The wrapper delegates response transmission and retains stream ownership.
    """

    def __init__(self, response: StarletteResponse) -> None:
        """Retain the response returned by an ASGI integration.

        Args:
            response: FastAPI or Starlette response.
        """
        self._response = response
        super().__init__(content=b"", status_code=response.status_code)

    @property
    def status_code(self) -> int:
        """Return the backend response status code.

        Returns:
            Status selected by the FastAPI or Starlette response.
        """
        return self._response.status_code

    @status_code.setter
    def status_code(self, value: int) -> None:
        """Keep Starlette's response status synchronized with its delegate.

        Args:
            value: Status assigned by Starlette response initialization.
        """
        self._response.status_code = value

    @property
    def headers(self) -> MutableHeaders:
        """Expose the backend headers modified by native middleware.

        Returns:
            The wrapped response's current fields without reading its body.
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
        """Return a Starlette response that delegates to the backend value.

        Returns:
            This adapter, which retains the wrapped response and stream.
        """
        return self

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Delegate transmission and finalize streaming generators.

        Args:
            scope: ASGI connection scope supplied by the server.
            receive: ASGI receiver used by the wrapped response.
            send: ASGI sender used by the wrapped response.

        Cancellation is shielded while a Starlette stream closes its source.
        """
        try:
            await self._response(scope, receive, send)
        finally:
            if isinstance(self._response, StarletteStreamingResponse):
                iterator = self._response.body_iterator
                if isinstance(iterator, AsyncGenerator):
                    with CancelScope(shield=True):
                        await iterator.aclose()

    _response: StarletteResponse


def adapt_middleware_response(
    response: object,
) -> HttpResponse:
    """Normalize backend responses before native middleware continues.

    Args:
        response: Value returned by one middleware implementation.

    Returns:
        A native response contract suitable for the next middleware.
    """
    if isinstance(response, HttpResponse):
        return response
    if isinstance(response, StarletteResponse):
        return NativeHttpResponseAdapter(response)
    raise TypeError(_INVALID_MIDDLEWARE_RESPONSE_ERROR)
