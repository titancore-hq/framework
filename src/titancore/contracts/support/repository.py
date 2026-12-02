"""Define the common repository contract.

The existence check is shared by synchronous and asynchronous repositories.
"""

from __future__ import annotations

from typing import Protocol


class Repository[ResultT](Protocol):
    """Describe the existence check supported by all repositories.

    The result type distinguishes immediate values from awaitables.
    """

    def has(self, key: str) -> ResultT:
        """Check whether the repository contains the requested key.

        Async repositories return an awaitable result.
        """
        ...


__all__ = ["Repository"]
