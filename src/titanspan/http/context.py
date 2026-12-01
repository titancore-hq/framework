"""Select the native request used by the route handler.

Context variables preserve the parser cache across framework injection.
"""

from collections.abc import Callable, Coroutine
from contextvars import ContextVar
from functools import wraps

from starlette.requests import Request as BaseRequest
from starlette.responses import Response as BaseResponse

_current: ContextVar[BaseRequest | None] = ContextVar(
    "titanspan_http_request", default=None
)


def current_request() -> BaseRequest:
    """Return the native request selected by the current route.

    Returns:
        Request whose parsing cache is shared with FastAPI.

    Raises:
        RuntimeError: If called outside a framework route context.
    """
    request = _current.get()
    if request is None:
        message = "No active framework HTTP request."
        raise RuntimeError(message)
    return request


def bind_request(
    handler: Callable[[BaseRequest], Coroutine[object, object, BaseResponse]],
) -> Callable[[BaseRequest], Coroutine[object, object, BaseResponse]]:
    """Bind the route's parser context around its handler.

    Args:
        handler: Native route handler or middleware chain.

    Returns:
        Context-preserving HTTP handler.
    """

    @wraps(handler)
    async def dispatch(request: BaseRequest) -> BaseResponse:
        """Select the active request while executing the handler.

        Args:
            request: Native route request.

        Returns:
            The route response.
        """
        token = _current.set(request)
        try:
            return await handler(request)
        finally:
            _current.reset(token)

    return dispatch


__all__: list[str] = []
