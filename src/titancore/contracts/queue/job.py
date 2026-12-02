"""Declare application jobs independently of the transport engine.

Payloads and results must be JSON-compatible data.
"""

from abc import ABC, abstractmethod
from collections.abc import Awaitable


class Job(ABC):
    """Resolve job dependencies in the worker's own application.

    CPU-intensive implementations may inject the existing Parallel service.
    """

    @abstractmethod
    def handle(self, payload: dict[str, object]) -> object | Awaitable[object]:
        """Execute one delivery of an application job.

        Args:
            payload: Versioned application-owned JSON data.

        Returns:
            JSON-compatible completion data.
        """
        ...


__all__ = ["Job"]
