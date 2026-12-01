"""Exercise the installed package through a real FastAPI request.

The script runs outside the repository import path and checks configuration,
provider injection, ASGI startup, and Dishka resource shutdown.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, cast

from fastapi.testclient import TestClient

if __package__:
    from scripts.ci.runtime_smoke_provider import SmokeProvider

    # The injection decorator resolves this annotation at runtime.
    from scripts.ci.runtime_smoke_service import SmokeService
else:
    from runtime_smoke_provider import SmokeProvider

    # The injection decorator resolves this annotation at runtime.
    from runtime_smoke_service import SmokeService  # noqa: TC002
from titanspan import Application
from titanspan.dependencies import FromDishka, inject
from titanspan.foundation import ApplicationLifecycleError
from titanspan.foundation.bootstrap import default_bootstrappers
from titanspan.foundation.http import Kernel

if TYPE_CHECKING:
    from httpx2 import Client

    from titanspan.config import Repository

HTTP_OK = 200


def main() -> int:
    """Run the installed package smoke and return its process status.

    Returns:
        Zero after the package resolves a real ASGI request.

    Raises:
        RuntimeError: If HTTP, injection, or lifecycle behavior fails.
    """
    application = Application()
    application.register(SmokeProvider())
    kernel = Kernel(application)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application["config"])
    config.set("app.name", "Installed Titanspan")

    @kernel.asgi.get("/health")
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

    with TestClient(kernel.asgi) as client:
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
