"""Verify FastAPI and Validation render safe request errors.

The real ASGI host keeps rejected values out of 422 responses.
"""

from http import HTTPStatus
from typing import Annotated

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from titanspan.facades import Validation
from titanspan.foundation import Application
from titanspan.validation import ValidationServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
_PRIVATE_VALUE = "private-marker-not-in-response"


class RequestInput(BaseModel):
    """Represent an ASGI request schema with a rejected value.

    The length constraint makes the test input fail.
    """

    secret: Annotated[str, Field(min_length=80)]


class TypedInput(BaseModel):
    """Represent a reusable Pydantic schema for the Validation service.

    The count field exercises native type conversion errors.
    """

    count: int


def test_fastapi_validation_response_does_not_echo_rejected_values() -> None:
    """Hide FastAPI request errors that contain untrusted input data.

    Returns:
        None.
    """
    application = Application(
        providers=(ValidationServiceProvider(),),
    )

    @application.asgi.post("/fastapi")
    async def fastapi_route(payload: RequestInput) -> dict[str, object]:
        """Return a valid request value for the ASGI route.

        Args:
            payload: Pydantic-validated request body.

        Returns:
            The accepted secret field.
        """
        return {"secret": payload.secret}

    @application.asgi.post("/service")
    async def validation_route(
        payload: dict[str, object],
    ) -> dict[str, object]:
        """Validate a parsed request using the application service.

        Args:
            payload: Request data already parsed by FastAPI.

        Returns:
            Typed data accepted by the configured Validation service.
        """
        return Validation.validate(payload, TypedInput).model_dump()

    with TestClient(application.asgi) as client:
        native = client.post(
            "/fastapi",
            json={"secret": _PRIVATE_VALUE},
        )
        service = client.post(
            "/service",
            json={"count": _PRIVATE_VALUE},
        )

    assert native.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert native.json() == {
        "detail": "Request validation failed.",
        "errors": {"request": ["Input is invalid."]},
    }
    assert _PRIVATE_VALUE not in native.text
    assert service.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert service.json() == {
        "detail": "Request validation failed.",
        "errors": {"count": ["Input should be a valid integer"]},
    }
    assert _PRIVATE_VALUE not in service.text
