"""Verify maintenance policy runs before HTTP route dispatch.

The tests exercise the canonical application builder and real ASGI stack.
"""

from collections.abc import Awaitable, Callable
from http import HTTPStatus

import pytest
from fastapi.testclient import TestClient

from titanspan.foundation import Application, ApplicationBuilder

pytestmark = pytest.mark.integration


def test_maintenance_response_precedes_size_checks_and_exempts_paths() -> None:
    """Return maintenance responses before route and size-limit handling.

    Exempt health paths remain available during an application outage.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "maintenance"},
                "http": {
                    "server": {
                        "max_body_size": 4,
                        "maintenance_enabled": True,
                        "maintenance_retry_after": 60,
                        "maintenance_refresh": 15,
                        "maintenance_exceptions": ["/healthz"],
                    }
                },
            }
        )
        .build()
    )
    handled: list[str] = []

    def endpoint(name: str) -> Callable[[], Awaitable[dict[str, str]]]:
        """Build a route handler that records successful dispatch.

        Args:
            name: Safe route label stored in the test trace.

        Returns:
            An endpoint returning its label after execution.
        """

        async def handle() -> dict[str, str]:
            """Record execution to distinguish excluded routes.

            The recorded labels remain local to this request test.
            """
            handled.append(name)
            return {"route": name}

        return handle

    application.asgi.add_api_route(
        "/status",
        endpoint("status"),
        methods=["POST"],
    )
    application.asgi.add_api_route(
        "/healthz",
        endpoint("health"),
    )

    with TestClient(application.asgi) as client:
        unavailable = client.post("/status", content=b"12345")
        health = client.get("/healthz")

    assert unavailable.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert unavailable.headers["retry-after"] == "60"
    assert unavailable.headers["refresh"] == "15"
    assert unavailable.headers["x-frame-options"] == "DENY"
    assert health.status_code == HTTPStatus.OK
    assert health.json() == {"route": "health"}
    assert handled == ["health"]


def test_disabled_maintenance_mode_dispatches_normally() -> None:
    """Keep requests available when maintenance mode is not enabled.

    The canonical default remains non-disruptive for normal applications.
    """
    application = ApplicationBuilder(Application).build()

    async def endpoint() -> dict[str, str]:
        """Return the route's successful availability response.

        The default application remains available for normal requests.
        """
        return {"ready": "yes"}

    application.asgi.add_api_route(
        "/ready",
        endpoint,
    )

    with TestClient(application.asgi) as client:
        result = client.get("/ready")

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {"ready": "yes"}
