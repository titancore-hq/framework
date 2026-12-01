"""Verify the delegated FastAPI and Dishka application boundary.

The application configuration and service provider are resolved through the
same container that serves real ASGI requests.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

if TYPE_CHECKING:
    from httpx2 import Client

from tests.integration.foundation.example_provider import ExampleProvider
from tests.integration.foundation.greeting import Greeting

from titanspan import Application
from titanspan.config import Repository as ConfigRepository
from titanspan.dependencies import FromDishka, inject
from titanspan.foundation import ApplicationLifecycleError
from titanspan.foundation.http import Kernel

pytestmark = [pytest.mark.architecture, pytest.mark.integration]
HTTP_OK = 200


def create_application(tmp_path: Path) -> tuple[Application, Kernel]:
    """Build an ASGI application with config and a real provider.

    Returns:
        The unstarted application and its HTTP kernel.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(
        "name: Example service\n",
        encoding="utf-8",
    )
    application = Application(
        base_path=tmp_path,
        providers=(ExampleProvider(),),
    )
    kernel = Kernel(application)

    @kernel.asgi.get("/welcome")
    @inject
    async def welcome(
        greeting: FromDishka[Greeting],
        config: FromDishka[ConfigRepository],
    ) -> dict[str, str]:
        """Return services resolved for one real HTTP request.

        Args:
            greeting: Greeting service resolved by Dishka.
            config: Application configuration resolved by Dishka.

        Returns:
            The configured application name and service greeting.
        """
        return {
            "application": config.string("app.name"),
            "message": greeting.name,
        }

    return application, kernel


def test_asgi_requests_resolve_config_and_providers(tmp_path: Path) -> None:
    """Serve an HTTP request with shared config and provider services.

    The route proves both dependencies use the same application context.
    """
    application, kernel = create_application(tmp_path)

    with TestClient(kernel.asgi) as client:
        # Starlette's TestClient inherits HTTPX2's typed Client request API.
        response = cast("Client", client).get("/welcome")

    assert response.status_code == HTTP_OK
    assert response.json() == {
        "application": "Example service",
        "message": "Example service",
    }
    with pytest.raises(ApplicationLifecycleError):
        _ = application.services
