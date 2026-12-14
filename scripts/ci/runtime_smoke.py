"""Exercise the installed package through a real FastAPI request.

The script runs outside the repository import path and checks configuration,
provider injection, ASGI startup, and container resource shutdown.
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
from titancore import Application
from titancore.config import Repository
from titancore.foundation import ApplicationLifecycleError
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.foundation.http import FromContainer, Kernel, inject

if TYPE_CHECKING:
    from httpx2 import Client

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
    config = cast("Repository", application.make(Repository))
    config.set("app.name", "Installed Titancore")

    @kernel.asgi.get("/health")
    @inject
    async def health(
        service: FromContainer[SmokeService],
    ) -> dict[str, str]:
        """Return the service value resolved for one request.

        Args:
            service: Application-scoped service resolved by the container.

        Returns:
            A health response containing the configured app name.
        """
        return {"application": service.application_name, "status": "ok"}

    with TestClient(kernel.asgi) as client:
        # Starlette's TestClient inherits HTTPX2's typed Client request API.
        response = cast("Client", client).get("/health")
    if response.status_code != HTTP_OK or response.json() != {
        "application": "Installed Titancore",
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

    sys.stdout.write("Installed Titancore ASGI smoke passed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
