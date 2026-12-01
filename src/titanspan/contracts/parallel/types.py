"""Type work accepted by native executors.

Process jobs must satisfy Python's normal pickling requirements.
"""

from collections.abc import Callable

type Task[T] = Callable[[], T]

__all__ = ["Task"]
