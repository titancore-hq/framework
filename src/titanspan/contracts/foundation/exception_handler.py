"""Define the shared application exception handler contract.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ExceptionHandler(Protocol):
    """Describe reporting and rendering used by HTTP and console kernels.

    This declaration defines a documented Titanspan boundary.
    """

    def report(self, exception: BaseException) -> None:
        """Report an exception through the application logger.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def render(
        self,
        exception: BaseException,
    ) -> tuple[int, dict[str, object]]:
        """Render an exception as a status code and response body.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def render_for_console(self, exception: BaseException) -> str:
        """Render an exception for a future console kernel.

        This declaration defines a documented Titanspan boundary.
        """
        ...


__all__ = ["ExceptionHandler"]
