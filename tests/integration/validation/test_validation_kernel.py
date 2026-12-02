"""Exercise schema validation through application services and HTTP routes.

Pydantic owns constraints while the kernel renders expected API failures.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from titancore import Application
from titancore.contracts.validation import Factory as ValidationFactoryContract
from titancore.facades import Validator
from titancore.foundation.http import FromContainer, Kernel, inject
from titancore.http import Request
from titancore.routing import Router
from titancore.validation import Factory, ValidationServiceProvider

if TYPE_CHECKING:
    from httpx2 import Client

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
HTTP_UNPROCESSABLE_CONTENT = 422


class CreateProfile(BaseModel):
    """Constrain API input with native model declarations.

    Unknown fields retain the model's default ignore policy.
    """

    name: str = Field(min_length=2)
    age: int = Field(ge=18)


@pytest.mark.anyio
async def test_factory_contract_aliases_and_facade(tmp_path: Path) -> None:
    """Resolve one factory through concrete, contract, key, and facade.

    Each facade call creates an independent validation result.
    """
    application = Application(tmp_path)
    application.register(ValidationServiceProvider())
    async with application:
        factory = await application.get(Factory)
        assert application.make(ValidationFactoryContract) is factory
        assert application["validator"] is factory
        assert Validator.factory() is factory
        outcome = Validator.make({"name": "Ada", "age": "21"}, CreateProfile)
        assert outcome.passes()
        assert Validator.validate(
            {"name": "Grace", "age": 30}, CreateProfile
        ) == {"name": "Grace", "age": 30}


def test_request_validation_and_api_failures(tmp_path: Path) -> None:
    """Validate combined request input and render invalid values as 422.

    JSON, form, query, and facade paths share the same schema boundary.
    """
    application = Application(tmp_path)
    application.register(ValidationServiceProvider())
    kernel = Kernel(application)
    router = cast("Router", application.make(Router))

    @inject
    async def create(request: FromContainer[Request]) -> dict[str, object]:
        """Validate input through the framework request adapter.

        Args:
            request: Request selected by the HTTP provider.

        Returns:
            Validated values after native coercion.
        """
        return await request.validate(CreateProfile)

    @inject
    async def strict(request: FromContainer[Request]) -> dict[str, object]:
        """Use the facade with strict Pydantic validation.

        Args:
            request: Request selected by the HTTP provider.

        Returns:
            Strictly validated fields.
        """
        return Validator.validate(
            await request.all(), CreateProfile, strict=True
        )

    router.post("/profiles", create)
    router.post("/strict", strict)
    with TestClient(kernel.asgi) as native_client:
        client = cast("Client", native_client)
        response = client.post(
            "/profiles?age=21", json={"name": "Ada", "extra": "ignored"}
        )
        assert response.json() == {"name": "Ada", "age": 21}
        form = client.post("/profiles", data={"name": "Grace", "age": "30"})
        assert form.json() == {"name": "Grace", "age": 30}
        invalid = client.post(
            "/profiles", json={"name": "x", "age": "private-value"}
        )
        assert invalid.status_code == HTTP_UNPROCESSABLE_CONTENT
        assert invalid.json()["message"] == "The given data was invalid."
        assert set(invalid.json()["errors"]) == {"name", "age"}
        assert "private-value" not in invalid.text
        missing = client.post("/profiles", json={})
        assert set(missing.json()["errors"]) == {"name", "age"}
        strict_response = client.post(
            "/strict", json={"name": "Ada", "age": "21"}
        )
        assert strict_response.status_code == HTTP_UNPROCESSABLE_CONTENT
