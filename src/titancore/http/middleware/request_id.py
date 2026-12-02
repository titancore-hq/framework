"""Attach server-owned request identifiers at the HTTP integration boundary.

Domain streams can retain their explicitly assigned correlation identifier.
"""

from uuid import uuid4

from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request as BaseRequest
from starlette.responses import Response as BaseResponse


class RequestIdMiddleware:
    """Set response correlation without trusting an incoming request header.

    The HTTP host retains request and response transport ownership.
    """

    async def __call__(
        self, request: BaseRequest, call_next: RequestResponseEndpoint
    ) -> BaseResponse:
        """Preserve an application-produced ID or generate a fresh one.

        Args:
            request: Native request supplied by the HTTP integration.
            call_next: Remaining route middleware and handler.

        Returns:
            The response carrying its server-selected identifier.
        """
        response = await call_next(request)
        response.headers.setdefault("X-Request-ID", uuid4().hex)
        return response


__all__ = ["RequestIdMiddleware"]
