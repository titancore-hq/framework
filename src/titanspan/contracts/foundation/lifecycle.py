"""Define callback types for the FastAPI application lifecycle.

Application construction and exception dispatch remain Foundation behavior.
"""

from collections.abc import Awaitable, Callable

from starlette.requests import Request
from starlette.responses import Response

type ApplicationLifecycleCallback = Callable[[], object | Awaitable[object]]
type ApplicationExceptionHandler = Callable[
    [Request, Exception], Response | Awaitable[Response]
]

__all__ = [
    "ApplicationExceptionHandler",
    "ApplicationLifecycleCallback",
]
