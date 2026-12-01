"""Verify the foundation HTTP kernel composes a real ASGI application.

The test keeps HTTP lifecycle wiring outside the application composition
class while exercising a real request through the public boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

from titanspan import Application
from titanspan.foundation.http import Kernel

if TYPE_CHECKING:
    from httpx2 import Client

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
HTTP_OK = 200


def test_application_delegates_http_host_to_kernel() -> None:
    """Build and serve the ASGI host through the foundation kernel.

    FastAPI and lifespan orchestration belong to the HTTP kernel module.
    """
    application = Application()
    kernel = Kernel(application)

    assert not hasattr(application, "kernel")
    assert not hasattr(application, "asgi")

    @kernel.asgi.get("/health")
    async def health() -> dict[str, str]:
        """Return a small health response for the integration request.

        The route confirms the kernel serves a real ASGI request.
        """
        return {"status": "ok"}

    with TestClient(kernel.asgi) as client:
        response = cast("Client", client).get("/health")

    assert response.status_code == HTTP_OK
    assert response.json() == {"status": "ok"}
