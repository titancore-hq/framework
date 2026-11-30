"""Install safe validation responses on the native FastAPI host.

FastAPI owns request parsing while Validation owns public failure shapes.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from titanspan.validation.exceptions import ValidationException
from titanspan.validation.response import ValidationErrorBody


def install_validation_handlers(application: FastAPI) -> None:
    """Register stable 422 responses for framework and FastAPI failures.

    Args:
        application: Native FastAPI host created by Foundation.
    """

    @application.exception_handler(ValidationException)
    async def handle_validation_exception(
        request: Request,
        error: ValidationException,
    ) -> JSONResponse:
        """Render safe schema and rule errors grouped by field.

        Args:
            request: ASGI request associated with the validation failure.
            error: Native error containing safe field details.

        Returns:
            A JSON response with status 422.
        """
        _ = request
        body = ValidationErrorBody(
            detail=ValidationErrorBody.DEFAULT_DETAIL,
            errors={
                field: list(messages)
                for field, messages in error.field_errors.items()
            },
        )
        return JSONResponse(body.to_json(), status_code=422)

    @application.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request,
        error: RequestValidationError,
    ) -> JSONResponse:
        """Hide rejected values and backend details from HTTP responses.

        Args:
            request: ASGI request associated with the parsing failure.
            error: FastAPI details that may contain untrusted input values.

        Returns:
            A stable JSON response with status 422.
        """
        # Request details may contain credentials, arbitrary keys, or values.
        _ = request, error
        body = ValidationErrorBody(
            detail=ValidationErrorBody.DEFAULT_DETAIL,
            errors={"request": ["Input is invalid."]},
        )
        return JSONResponse(body.to_json(), status_code=422)


__all__ = ["install_validation_handlers"]
