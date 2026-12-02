"""Verify generic request correlation belongs to framework HTTP integration.

Application-produced stream identifiers remain authoritative.
"""

from pathlib import Path
from typing import cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from titancore import Application
from titancore.foundation.http import Kernel
from titancore.http import JsonResponse
from titancore.http.exceptions import HttpException
from titancore.http.middleware import RequestIdMiddleware
from titancore.routing import Router

HTTP_NOT_FOUND = 404

pytestmark = pytest.mark.integration


def test_request_ids_ignore_client_values_and_preserve_server_values(
    tmp_path: Path,
) -> None:
    """Generate identifiers without overwriting a domain stream's identifier.

    Args:
        tmp_path: Isolated application root.
    """
    application = Application(tmp_path)
    kernel = Kernel(application)
    router = cast("Router", application.make(Router))
    router.get("/generated", lambda: {"ok": True}).middleware(
        RequestIdMiddleware()
    )
    router.get(
        "/owned",
        lambda: JsonResponse(
            {"ok": True},
            headers={"X-Request-ID": "server-owned"},
        ),
    ).middleware(RequestIdMiddleware())

    def denied() -> None:
        """Raise an expected status without importing host exception classes.

        The native HTTP handler renders the framework exception boundary.
        """
        message = "Missing resource."
        raise HttpException(404, message)

    router.get("/denied", denied)
    with TestClient(kernel.asgi) as client:
        response = client.get("/generated", headers={"X-Request-ID": "client"})
        assert client.get("/denied").status_code == HTTP_NOT_FOUND
        identifier = response.headers["X-Request-ID"]
        assert UUID(identifier).hex == identifier
        assert client.get("/owned").headers["X-Request-ID"] == "server-owned"
