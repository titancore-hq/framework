"""Verify the delegated FastAPI and application-container boundary.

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

from titanspan import Application, Config
from titanspan.config import Repository as ConfigRepository
from titanspan.foundation import ApplicationLifecycleError
from titanspan.foundation.http import FromContainer, Kernel, inject

pytestmark = [pytest.mark.architecture, pytest.mark.integration]
HTTP_OK = 200
HTTP_INTERNAL_ERROR = 500


def test_http_kernel_hides_unexpected_error_details(tmp_path: Path) -> None:
    """Return a generic body when an application endpoint raises.

    Internal exception messages belong in application logs.
    """
    kernel = Kernel(Application(tmp_path))

    @kernel.asgi.get("/broken")
    def broken() -> None:
        """Raise an exception containing a private diagnostic.

        The response must stay independent from that diagnostic.
        """
        message = "private diagnostic"
        raise RuntimeError(message)

    with TestClient(kernel.asgi, raise_server_exceptions=False) as client:
        response = cast("Client", client).get("/broken")

    assert response.status_code == HTTP_INTERNAL_ERROR
    assert response.json() == {"detail": "Internal Server Error"}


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
    application = Application(base_path=tmp_path)
    kernel = Kernel(application)

    @kernel.asgi.get("/welcome")
    @inject
    async def welcome(
        greeting: FromContainer[Greeting],
        config: FromContainer[ConfigRepository],
    ) -> dict[str, str]:
        """Return services resolved for one real HTTP request.

        Args:
            greeting: Greeting service resolved by the container.
            config: Application configuration resolved by the container.

        Returns:
            The configured application name and service greeting.
        """
        return {
            "application": config.string("app.name"),
            "message": greeting.name,
        }

    application.register(ExampleProvider())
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


def test_http_facades_follow_the_request_application(tmp_path: Path) -> None:
    """Resolve facade values independently in two HTTP kernels.

    The most recently configured application cannot replace request state.
    """
    first, second = (
        build_facade_host(tmp_path / name, name) for name in ("first", "second")
    )
    with (
        TestClient(first.asgi) as first_client,
        TestClient(second.asgi) as second_client,
    ):
        assert cast("Client", first_client).get("/name").json() == "first"
        assert cast("Client", second_client).get("/name").json() == "second"


def build_facade_host(root: Path, name: str) -> Kernel:
    """Create a host with a distinct configuration value.

    The route reads its value through the public facade.
    """
    config = root / "config"
    config.mkdir(parents=True)
    (config / "app.yaml").write_text(f"name: {name}\n", encoding="utf-8")
    kernel = Kernel(Application(root))

    @kernel.asgi.get("/name")
    async def read_name() -> str:
        """Read the request application's configuration name.

        The facade selects the application serving this request.
        """
        return Config.string("app.name")

    return kernel
