"""Describe native HTTP response construction and observation.

Response types avoid exposing the ASGI implementation used by the server
adapter.
"""

from collections.abc import (
    AsyncIterable,
    Awaitable,
    Callable,
    Mapping,
    MutableMapping,
)
from typing import (
    Any,
    Protocol,
    Self,
    runtime_checkable,
)

from titanspan.contracts.http.cookies import (
    DEFAULT_COOKIE_OPTIONS,
    CookieOptions,
)
from titanspan.contracts.http.events import ServerSentEvent
from titanspan.contracts.http.types import JsonValue

# ASGI message and scope keys are dynamically extensible by specification.
type AsgiScope = MutableMapping[str, Any]
type AsgiMessage = MutableMapping[str, Any]
type AsgiReceive = Callable[[], Awaitable[AsgiMessage]]
type AsgiSend = Callable[[AsgiMessage], Awaitable[None]]


@runtime_checkable
class HttpResponse(Protocol):
    """Represent a response that can be returned from an ASGI endpoint.

    Callers rely on native contracts, not concrete backend types.
    """

    @property
    def status_code(self) -> int:
        """Return the numeric HTTP status code.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    @property
    def headers(self) -> Mapping[str, str]:
        """Return the response headers.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def with_header(self, name: str, value: str) -> Self:
        """Set a response header and return this response.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def with_cookie(
        self,
        name: str,
        value: str,
        *,
        options: CookieOptions = DEFAULT_COOKIE_OPTIONS,
    ) -> Self:
        """Append a response cookie using secure default attributes.

        Args:
            name: Cookie name.
            value: Cookie value.
            options: Cookie attributes with secure defaults.

        Returns:
            This response for fluent mutation.
        """
        ...

    def without_cookie(
        self,
        name: str,
        *,
        options: CookieOptions = DEFAULT_COOKIE_OPTIONS,
    ) -> Self:
        """Expire a response cookie using its original scope.

        Args:
            name: Cookie name to expire.
            options: Cookie attributes matching the original scope.

        Returns:
            This response for fluent mutation.
        """
        ...


@runtime_checkable
class AsgiResponse(Protocol):
    """Represent a FastAPI or Starlette response accepted by middleware.

    This contract lets middleware return FastAPI or Starlette responses
    without exposing either backend package in a public type signature.
    """

    @property
    def status_code(self) -> int:
        """Return the status sent by this response.

        Returns:
            The status code sent to the ASGI client.
        """
        ...

    @property
    def headers(self) -> Mapping[str, str]:
        """Expose current response headers for middleware inspection.

        Returns:
            Read-only header values visible to the response contract.
        """
        ...

    async def __call__(
        self,
        scope: AsgiScope,
        receive: AsgiReceive,
        send: AsgiSend,
    ) -> None:
        """Transmit this response through one ASGI request lifecycle.

        Args:
            scope: Mutable ASGI connection metadata.
            receive: ASGI message receiver.
            send: ASGI response sender.
        """
        ...


@runtime_checkable
class ResponseFactory(Protocol):
    """Construct server responses through native typed operations.

    Callers rely on native contracts, not concrete backend types.
    """

    def __call__(
        self,
        content: str | bytes | None = None,
        *,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResponse:
        """Construct a plain text or byte response.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def json(
        self,
        content: JsonValue,
        *,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResponse:
        """Construct a JSON response from a JSON-compatible value.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def redirect(
        self,
        location: str,
        *,
        status: int = 303,
    ) -> HttpResponse:
        """Construct a redirect after validating the location header.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def html(
        self,
        content: str,
        *,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResponse:
        """Construct an HTML response.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def no_content(self, *, status: int = 204) -> HttpResponse:
        """Construct an empty response for a bodyless status.

        Supported statuses are 204, 205, and 304.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def stream(
        self,
        content: AsyncIterable[bytes | str],
        *,
        content_type: str = "application/octet-stream",
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResponse:
        """Construct a response that forwards an async iterator directly.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def event_stream(
        self,
        events: AsyncIterable[ServerSentEvent | JsonValue],
        *,
        status: int = 200,
    ) -> HttpResponse:
        """Construct an incrementally encoded Server-Sent Event response.

        Callers rely on native contracts, not concrete backend types.
        """
        ...

    def download(
        self,
        path: str,
        *,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> HttpResponse:
        """Construct a file response for a trusted application path.

        Callers rely on native contracts, not concrete backend types.
        """
        ...


__all__ = [
    "AsgiMessage",
    "AsgiReceive",
    "AsgiResponse",
    "AsgiScope",
    "AsgiSend",
    "HttpResponse",
    "ResponseFactory",
]
