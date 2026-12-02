"""Verify plain service annotations at the delegated HTTP boundary.

FastAPI keeps query, body, and native request parameters.
"""

from pathlib import Path
from typing import Annotated

import pytest
from fastapi import Depends, Query, Request
from fastapi.testclient import TestClient
from tests.integration.foundation.example_provider import ExampleProvider
from tests.integration.foundation.greeting import Greeting
from tests.integration.foundation.welcome_input import WelcomeInput

from titancore import Application
from titancore.contracts.http import Request as RequestContract
from titancore.foundation.http import Kernel, inject
from titancore.http import Request as FrameworkRequest

HTTP_OK = 200
HTTP_INVALID = 422

pytestmark = [pytest.mark.integration, pytest.mark.architecture]


@pytest.mark.parametrize("asynchronous", [True, False])
def test_plain_service_annotations_preserve_http_inputs(
    tmp_path: Path, asynchronous: bool
) -> None:
    """Resolve services while leaving HTTP input validation with FastAPI.

    Args:
        tmp_path: Isolated application configuration root.
        asynchronous: Whether the endpoint executes asynchronously.
    """
    config = tmp_path / "config"
    config.mkdir()
    (config / "app.yaml").write_text("name: Example\n", encoding="utf-8")
    application = Application(tmp_path)
    application.register(ExampleProvider())
    kernel = Kernel(application)

    def welcome(
        service: Greeting,
        payload: WelcomeInput,
        request: Request,
        count: Annotated[int, Query(gt=0)] = 1,
    ) -> dict[str, str | int]:
        """Combine an injected service with validated request data.

        Args:
            service: Container-owned greeting service.
            payload: Pydantic request body.
            request: Native request supplied by FastAPI.
            count: Validated query count.

        Returns:
            Values from each independent input boundary.
        """
        return {
            "service": service.name,
            "recipient": payload.name,
            "path": request.url.path,
            "count": count,
        }

    async def async_welcome(
        service: Greeting,
        payload: WelcomeInput,
        request: Request,
        count: Annotated[int, Query(gt=0)] = 1,
    ) -> dict[str, str | int]:
        """Run the same input contract through an asynchronous endpoint.

        Args:
            service: Container-owned greeting service.
            payload: Pydantic request body.
            request: Native request supplied by FastAPI.
            count: Validated query count.

        Returns:
            Values from the shared example action.
        """
        return welcome(service, payload, request, count)

    endpoint = async_welcome if asynchronous else welcome
    kernel.asgi.post("/welcome")(inject(endpoint))
    with TestClient(kernel.asgi) as client:
        response = client.post("/welcome?count=2", json={"name": "Ada"})
        assert response.status_code == HTTP_OK
        assert response.json() == {
            "service": "Example",
            "recipient": "Ada",
            "path": "/welcome",
            "count": 2,
        }
        assert (
            client.post("/welcome?count=0", json={"name": "Ada"}).status_code
            == HTTP_INVALID
        )
        assert client.post("/welcome", json={}).status_code == HTTP_INVALID
        schema = client.get("/openapi.json").json()
        parameters = schema["paths"]["/welcome"]["post"]["parameters"]
        assert [item["name"] for item in parameters] == ["count"]


def test_plain_framework_request_and_contract_share_adapter(
    tmp_path: Path,
) -> None:
    """Resolve framework request classes and protocols through plain hints.

    Args:
        tmp_path: Isolated application root.
    """
    kernel = Kernel(Application(tmp_path))

    @kernel.asgi.get("/request")
    @inject
    async def show(
        request: FrameworkRequest, contract: RequestContract
    ) -> dict[str, str]:
        """Read the shared framework request adapter.

        Args:
            request: Framework request class registration.
            contract: Alias for the same request resource.

        Returns:
            The normalized framework request path.
        """
        assert request is contract
        return {"path": request.path()}

    with TestClient(kernel.asgi) as client:
        assert client.get("/request").json() == {"path": "request"}


def test_explicit_fastapi_dependency_keeps_its_factory(tmp_path: Path) -> None:
    """Preserve a supplied dependency factory for an opaque service type.

    Args:
        tmp_path: Isolated application root.
    """
    kernel = Kernel(Application(tmp_path))

    def greeting() -> Greeting:
        """Construct the dependency selected by this endpoint.

        Returns:
            A service independent of container registrations.
        """
        return Greeting("Explicit factory")

    dependency = Depends(greeting)

    @kernel.asgi.get("/explicit")
    @inject
    async def show(service: Greeting = dependency) -> dict[str, str]:
        """Return the service chosen by the explicit dependency.

        Args:
            service: Value produced by the endpoint's factory.

        Returns:
            Its configured greeting value.
        """
        return {"name": service.name}

    with TestClient(kernel.asgi) as client:
        assert client.get("/explicit").json() == {"name": "Explicit factory"}
