"""Type optional HTTP storage integration.

A lazy resolver keeps ordinary requests independent of filesystem setup.
"""

from collections.abc import Awaitable, Callable

from titanspan.contracts.filesystem import FilesystemManager

type FilesystemResolver = Callable[[], Awaitable[FilesystemManager]]

__all__ = ["FilesystemResolver"]
