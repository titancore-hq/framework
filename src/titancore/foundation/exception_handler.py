"""Report and render exceptions for framework kernels.

HTTP response handling belongs to the HTTP kernel.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titancore.contracts.foundation import (
    ExceptionHandler as ExceptionHandlerContract,
)
from titancore.logging import Logger

if TYPE_CHECKING:
    from collections.abc import Callable

    from titancore.contracts.logging import Logger as LoggerContract


class ExceptionHandler(ExceptionHandlerContract):
    """Provide one exception boundary for HTTP and future console kernels.

    A logger selector follows changes to the application default channel.
    """

    def __init__(
        self,
        logger: LoggerContract | Callable[[], LoggerContract] | None = None,
    ) -> None:
        """Create a handler using the supplied application logger.

        Args:
            logger: Logger or selector for unhandled exceptions. Standalone
                handlers default to the exceptions channel.
        """
        self._logger = logger or Logger("exceptions")

    def report(self, exception: BaseException) -> None:
        """Report an exception with its type and message as context.

        Args:
            exception: Unhandled exception to report.
        """
        logger = self._logger() if callable(self._logger) else self._logger
        logger.exception(
            str(exception) or type(exception).__name__,
            {"exception": type(exception).__name__},
        )

    def render_for_console(self, exception: BaseException) -> str:
        """Return a concise console representation.

        Callers control when the exception is reported.
        """
        return f"{type(exception).__name__}: {exception}"


__all__ = ["ExceptionHandler"]
