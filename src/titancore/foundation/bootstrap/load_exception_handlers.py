"""Register default HTTP exception handlers during bootstrap.

The HTTP kernel applies this mapping merged with handlers supplied
through ``Application.with_exceptions``. Reporting of unhandled
exceptions remains with the ``ExceptionHandler`` service registered
by ``LoadLogging``.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, cast

from fastapi.responses import JSONResponse

from titancore.auth.exceptions import AuthenticationError
from titancore.authorization.exceptions import AuthorizationError
from titancore.foundation.exception_handler import ExceptionHandler
from titancore.http.exceptions import HttpException, RequestParsingError
from titancore.validation.exceptions import ValidationError

if TYPE_CHECKING:
    from starlette.requests import Request
    from starlette.types import ExceptionHandler as HttpExceptionHandler

    from titancore.contracts import Application


class LoadExceptionHandlers:
    """Register default HTTP exception handlers during bootstrap.

    Handler registration runs after logging setup so the reporting
    exception handler service is available to the catch-all handler.
    """

    def bootstrap(self, app: Application) -> None:
        """Register the default HTTP exception handler mapping.

        Args:
            app: Application receiving the exception handler mapping.
        """
        handlers: dict[type[Exception], HttpExceptionHandler] = {
            AuthenticationError: _access_error,
            AuthorizationError: _access_error,
            HttpException: _http_error,
            RequestParsingError: _input_error,
            ValidationError: _validation_error,
            Exception: partial(_handle_exception, app),
        }
        app.instance("exception_handlers", handlers)


async def _http_error(_request: Request, exception: Exception) -> JSONResponse:
    """Render expected HTTP failures with their status and detail.

    Args:
        _request: Request that raised the HTTP failure.
        exception: HTTP exception being rendered.

    Returns:
        The structured HTTP failure response.
    """
    http_exception = cast("HttpException", exception)
    return JSONResponse(
        {"detail": http_exception.detail},
        status_code=http_exception.status_code,
        headers=http_exception.headers,
    )


async def _access_error(
    _request: Request, exception: Exception
) -> JSONResponse:
    """Render expected API access failures.

    Authentication failures include a bearer challenge.

    Args:
        _request: Request that raised the access failure.
        exception: Access exception being rendered.

    Returns:
        The structured access failure response.
    """
    unauthenticated = isinstance(exception, AuthenticationError)
    return JSONResponse(
        {"detail": str(exception)},
        status_code=401 if unauthenticated else 403,
        headers={"WWW-Authenticate": "Bearer"} if unauthenticated else None,
    )


async def _input_error(_request: Request, exception: Exception) -> JSONResponse:
    """Render structured input errors as API bad requests.

    The response contains no echoed request contents.

    Args:
        _request: Request that raised the input failure.
        exception: Input exception being rendered.

    Returns:
        The structured input failure response.
    """
    return JSONResponse({"detail": str(exception)}, status_code=400)


async def _validation_error(
    _request: Request, exception: Exception
) -> JSONResponse:
    """Render expected schema failures with field messages.

    Rejected input values and native error metadata are omitted.

    Args:
        _request: Request that raised the validation failure.
        exception: Validation exception being rendered.

    Returns:
        The structured validation failure response.
    """
    validation = cast("ValidationError", exception)
    return JSONResponse(
        {"message": str(validation), "errors": validation.errors()},
        status_code=422,
    )


async def _handle_exception(
    app: Application, _request: Request, exception: Exception
) -> JSONResponse:
    """Report unexpected failures and return a safe HTTP response.

    Args:
        app: Application owning the reporting exception handler.
        _request: Request that raised the unexpected failure.
        exception: Unhandled exception being reported.

    Returns:
        The generic internal error response.
    """
    handler = cast("ExceptionHandler", app.make(ExceptionHandler))
    handler.report(exception)
    return JSONResponse({"detail": "Internal Server Error"}, status_code=500)


__all__ = ["LoadExceptionHandlers"]
