"""Exercise repeated ASGI startup and shutdown for the application.

Each iteration uses FastAPI's real ASGI lifespan handling.
"""

from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

if TYPE_CHECKING:
    from httpx2 import Client

from titanspan import Application
from titanspan.foundation import ApplicationLifecycleError
from titanspan.foundation.http import Kernel

HTTP_OK = 200
LIFECYCLE_ITERATIONS = 20


@pytest.mark.stress
def test_application_can_start_and_stop_repeatedly() -> None:
    """Close the application container after repeated real HTTP requests.

    Each iteration creates an independent application, enters FastAPI's
    lifespan, serves a request, and verifies the container is closed.
    """
    for _ in range(LIFECYCLE_ITERATIONS):
        application = Application()
        kernel = Kernel(application)
        kernel.asgi.add_api_route(
            "/health",
            lambda: {"status": "ok"},
        )

        with TestClient(kernel.asgi) as client:
            # Starlette's TestClient inherits HTTPX2's typed Client API.
            response = cast("Client", client).get("/health")

        assert response.status_code == HTTP_OK
        assert response.json() == {"status": "ok"}
        with pytest.raises(ApplicationLifecycleError):
            _ = application.services
