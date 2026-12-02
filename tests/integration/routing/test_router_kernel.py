"""Verify discovered routes are served by the HTTP kernel.

The tests use a real temporary application route module and TestClient.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

from titancore import Application
from titancore.container import Provider, Scope, provide
from titancore.foundation.http import Kernel
from titancore.routing import Router

if TYPE_CHECKING:
    from httpx2 import Client

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
HTTP_OK = 200
HTTP_NOT_FOUND = 404


def test_kernel_discovers_api_routes_and_ignores_console_routes(
    tmp_path: Path,
) -> None:
    """Serve grouped API routes while leaving console files out of HTTP.

    The HTTP kernel owns API route discovery and dispatch.
    """
    routes = tmp_path / "routes"
    routes.mkdir()
    (routes / "api.py").write_text(
        "from titancore.facades import Route\n"
        "\n"
        "def status():\n"
        "    return {'status': 'ok'}\n"
        "\n"
        "Route.prefix('/api').group(\n"
        "    lambda: Route.get('/status', status).name('status')\n"
        ")\n",
        encoding="utf-8",
    )
    (routes / "console.py").write_text(
        "from titancore.facades import Route\n"
        "Route.get('/console-only', lambda: {'status': 'console'})\n",
        encoding="utf-8",
    )

    application = Application(base_path=tmp_path)
    kernel = Kernel(application)

    with TestClient(kernel.asgi) as client:
        response = cast("Client", client).get("/api/status")
        console_response = cast("Client", client).get("/console-only")

    assert response.status_code == HTTP_OK
    assert response.json() == {"status": "ok"}
    assert console_response.status_code == HTTP_NOT_FOUND


def test_router_service_is_shared_with_the_kernel(tmp_path: Path) -> None:
    """Expose the provider-owned Router through application array access.

    Kernel configuration keeps the same provider-owned router instance.
    """
    application = Application(base_path=tmp_path)
    kernel = Kernel(application)

    assert application.bound(Router)
    assert isinstance(application.make(Router), Router)
    assert kernel.asgi is kernel.asgi


def test_controller_actions_resolve_request_scoped_providers(
    tmp_path: Path,
) -> None:
    """Construct controllers through the same scope as injected endpoints.

    Each HTTP request gets its own controller instance.
    """

    class Controller:
        """Track invocations on a request-owned controller.

        A shared controller would accumulate successive requests.
        """

        calls = 0

        def run(self) -> int:
            """Return the current instance's invocation count.

            A fresh controller returns one.
            """
            self.calls += 1
            return self.calls

    class ControllerProvider(Provider):
        """Provide a request-owned controller.

        The native resolver controls instance creation.
        """

        @provide(scope=Scope.REQUEST)
        def controller(self) -> Controller:
            """Create the controller for the current request.

            A subsequent request resolves a fresh instance.
            """
            controller = Controller()
            controller.calls = 10
            return controller

    class PlainController(Controller):
        """Provide an unregistered controller for constructor resolution.

        It uses normal instance state without provider initialization.
        """

    application = Application(tmp_path)
    application.register(ControllerProvider())
    assert application.bound(Controller)
    kernel = Kernel(application)
    router = cast("Router", application.make(Router))
    router.get("/count", (Controller, "run"))
    router.get("/plain", (PlainController, "run"))
    with TestClient(kernel.asgi) as client:
        expected = 11
        assert cast("Client", client).get("/count").json() == expected
        assert cast("Client", client).get("/plain").json() == 1
        assert cast("Client", client).get("/count").json() == expected
