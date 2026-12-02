"""Define the shared application exception handler contract.

Reporting is independent of rendering for a given runtime.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ExceptionHandler(Protocol):
    """Describe reporting and rendering used by HTTP and console kernels.

    Reporting is independent of rendering for a given runtime.
    """

    def report(self, exception: BaseException) -> None:
        """Report an exception through the application logger.

        Args:
            exception: Exception supplied by the caller.
        """
        ...

    def render_for_console(self, exception: BaseException) -> str:
        """Render an exception for a future console kernel.

        Args:
            exception: Exception supplied by the caller.
        """
        ...


__all__ = ["ExceptionHandler"]
