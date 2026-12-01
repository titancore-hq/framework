"""Type independent asynchronous and synchronous jobs.

Callbacks are invoked without arguments after callers bind their inputs.
"""

from collections.abc import Awaitable, Callable

type Job[T] = Callable[[], T | Awaitable[T]]

__all__ = ["Job"]
