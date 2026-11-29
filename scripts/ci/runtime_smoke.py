"""Exercise the installed package through a real FastAPI request.

The script runs outside the repository import path and checks settings,
provider injection, ASGI startup, and Dishka resource shutdown.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, cast

from fastapi.testclient import TestClient

if TYPE_CHECKING:
    from httpx2 import Client

from titanspan import Application, Settings
from titanspan.dependencies import FromDishka, Provider, Scope, inject, provide
from titanspan.foundation import ApplicationLifecycleError

HTTP_OK = 200


class SmokeSettings(Settings):
    """Hold the application name supplied to the installed smoke.

    The model exercises settings registration across the installed package.
    """

    application_name: str


class SmokeService:
    """Return a value assembled from installed application settings.

    The service is resolved through Dishka during an HTTP request.
    """

    def __init__(self, application_name: str) -> None:
        """Retain the application name for the response.

        Args:
            application_name: Name resolved from application settings.
        """
        self.application_name = application_name


class SmokeProvider(Provider):
    """Provide a service through the installed Dishka integration.

    This verifies that applications can register native Dishka providers.
    """

    @provide(scope=Scope.APP)
    def service(self, settings: SmokeSettings) -> SmokeService:
        """Build the smoke service from injected settings.

        Args:
            settings: Settings registered by the application.

        Returns:
            The application-scoped smoke service.
        """
        return SmokeService(settings.application_name)


def main() -> int:
    """Run the installed package smoke and return its process status.

    Returns:
        Zero after the package resolves a real ASGI request.

    Raises:
        RuntimeError: If HTTP, injection, or lifecycle behavior fails.
    """
    application = Application(
        providers=(SmokeProvider(),),
        settings=SmokeSettings(application_name="Installed Titanspan"),
    )

    @application.asgi.get("/health")
    @inject
    async def health(
        service: FromDishka[SmokeService],
    ) -> dict[str, str]:
        """Return the service value resolved for one request.

        Args:
            service: Application-scoped service resolved by Dishka.

        Returns:
            A health response containing the configured app name.
        """
        return {"application": service.application_name, "status": "ok"}

    with TestClient(application.asgi) as client:
        # Starlette's TestClient inherits HTTPX2's typed Client request API.
        response = cast("Client", client).get("/health")
    if response.status_code != HTTP_OK or response.json() != {
        "application": "Installed Titanspan",
        "status": "ok",
    }:
        message = "The installed ASGI application returned an invalid response."
        raise RuntimeError(message)

    try:
        _services = application.services
    except ApplicationLifecycleError:
        container_closed = True
    else:
        container_closed = False
    if not container_closed:
        message = "The installed application did not close its container."
        raise RuntimeError(message)

    sys.stdout.write("Installed Titanspan ASGI smoke passed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
