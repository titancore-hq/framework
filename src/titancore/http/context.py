"""Select the native request used by the route handler.

Context variables preserve the parser cache across framework injection.
"""

from collections.abc import AsyncIterator
from contextvars import ContextVar

from starlette.requests import Request as BaseRequest

_current: ContextVar[BaseRequest | None] = ContextVar(
    "titancore_http_request", default=None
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


async def request_context(request: BaseRequest) -> AsyncIterator[None]:
    """Select the host request through a native HTTP dependency.

    Args:
        request: Request whose parser cache is owned by FastAPI.

    Yields:
        Control to dependency resolution, the endpoint, and its response.
    """
    token = _current.set(request)
    try:
        yield
    finally:
        _current.reset(token)


__all__: list[str] = []
