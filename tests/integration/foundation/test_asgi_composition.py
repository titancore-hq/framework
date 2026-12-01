"""Verify the delegated FastAPI and Dishka application boundary.

The application settings and service provider are resolved through the same
container that serves real ASGI requests.
"""

from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

if TYPE_CHECKING:
    from httpx2 import Client

from titanspan import Application
from titanspan.config import Settings
from titanspan.dependencies import FromDishka, Provider, Scope, inject, provide
from titanspan.foundation import ApplicationLifecycleError

pytestmark = [pytest.mark.architecture, pytest.mark.integration]
HTTP_OK = 200


class ExampleSettings(Settings):
    """Define application-owned settings for the integration test.

    The concrete type is the key Dishka uses to resolve these values.
    """

    application_name: str


class Greeting:
    """Represent one application-scoped greeting service.

    Its value comes from the settings instance used at bootstrap.
    """

    def __init__(self, name: str) -> None:
        """Store the configured application name.

        Args:
            name: Application name used in the response.
        """
        self.name = name


class ExampleProvider(Provider):
    """Provide the greeting service through Dishka.

    This exercises the dependency engine through a real provider.
    """

    @provide(scope=Scope.APP)
    def greeting(self, settings: ExampleSettings) -> Greeting:
        """Build the greeting from the registered settings instance.

        Args:
            settings: Settings instance passed into application composition.

        Returns:
            The application-scoped greeting service.
        """
        return Greeting(settings.application_name)


def create_application() -> Application:
    """Build an ASGI application with settings and a real provider.

    Returns:
        The unstarted application whose route uses Dishka injection.
    """
    application = Application(
        providers=(ExampleProvider(),),
        settings=ExampleSettings(application_name="Example service"),
    )

    @application.asgi.get("/welcome")
    @inject
    async def welcome(
        greeting: FromDishka[Greeting],
        settings: FromDishka[ExampleSettings],
    ) -> dict[str, str]:
        """Return services resolved for one real HTTP request.

        Args:
            greeting: Greeting service resolved by Dishka.
            settings: Application settings resolved by Dishka.

        Returns:
            The configured application name and service greeting.
        """
        return {
            "application": settings.application_name,
            "message": greeting.name,
        }

    return application


def test_asgi_requests_resolve_settings_and_providers() -> None:
    """Serve an HTTP request with shared settings and provider services.

    The route proves both dependencies use the same application context.
    """
    application = create_application()

    with TestClient(application.asgi) as client:
        # Starlette's TestClient inherits HTTPX2's typed Client request API.
        response = cast("Client", client).get("/welcome")

    assert response.status_code == HTTP_OK
    assert response.json() == {
        "application": "Example service",
        "message": "Example service",
    }
    with pytest.raises(ApplicationLifecycleError):
        _ = application.services
