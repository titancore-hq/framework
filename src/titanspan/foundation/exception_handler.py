"""Report and render exceptions for framework kernels.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from titanspan.contracts.foundation import ExceptionHandler as HandlerContract
from titanspan.logging import Logger

if TYPE_CHECKING:
    from titanspan.contracts.logging import Logger as LoggerContract


class ExceptionHandler(HandlerContract):
    """Provide one exception boundary for HTTP and future console kernels.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self, logger: LoggerContract | None = None) -> None:
        """Create a handler using the supplied application logger.

        Args:
            logger: Logger used to report unhandled exceptions. A fallback
                logger is created when the handler is used outside bootstrap.
        """
        self._logger = logger or Logger("exceptions")

    def report(self, exception: BaseException) -> None:
        """Report an exception with its type and message as context.

        This declaration defines a documented Titanspan boundary.
        """
        self._logger.exception(
            str(exception) or type(exception).__name__,
            {"exception": type(exception).__name__},
        )

    def render(
        self,
        exception: BaseException,
    ) -> tuple[int, dict[str, object]]:
        """Return a safe status and JSON-compatible body for an exception.

        This declaration defines a documented Titanspan boundary.
        """
        if isinstance(exception, HTTPException):
            return exception.status_code, {"detail": exception.detail}
        return 500, {"detail": "Internal Server Error"}

    def render_for_console(self, exception: BaseException) -> str:
        """Report and return a concise console representation.

        This declaration defines a documented Titanspan boundary.
        """
        self.report(exception)
        return f"{type(exception).__name__}: {exception}"

    async def handle(
        self,
        _request: object,
        exception: Exception,
    ) -> JSONResponse:
        """Report and render one unhandled HTTP exception.

        This declaration defines a documented Titanspan boundary.
        """
        self.report(exception)
        status, body = self.render(exception)
        return JSONResponse(content=body, status_code=status)


__all__ = ["ExceptionHandler"]
