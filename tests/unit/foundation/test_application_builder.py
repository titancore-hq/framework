"""Verify the fluent application builder and its HTTP composition.

The builder mirrors the skeleton ``create_app`` factory: configure the
root, register providers, supply routing/middleware/exceptions, and
create the ASGI application.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from starlette.middleware.base import BaseHTTPMiddleware

from titancore import Application
from titancore.container import Provider, Scope, provide
from titancore.foundation.console import Kernel as ConsoleKernel
from titancore.routing import Router

if TYPE_CHECKING:
    from pathlib import Path

    from starlette.middleware.base import RequestResponseEndpoint
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.types import ASGIApp

pytestmark = pytest.mark.unit
HTTP_OK = 200
HTTP_PROBE = 418
PING_STATUS = 7


class GreetingService:
    """Return one deterministic greeting for builder resolution checks.

    The service has no dependencies beyond its own message.
    """

    def message(self) -> str:
        """Return the greeting owned by this service.

        Returns:
            The fixed greeting used by the resolution assertions.
        """
        return "hello from the builder"


class GreetingServiceProvider(Provider):
    """Provide the greeting service like an application provider.

    The constructor takes no dependencies, matching framework providers.
    """

    def __init__(self) -> None:
        """Initialize the provider declarations.

        The greeting factory is declared on the provider base class.
        """
        super().__init__()

    @provide(scope=Scope.APP)
    def provide_greeting(self) -> GreetingService:
        """Create the application-scoped greeting service.

        Returns:
            The greeting service resolved through the container.
        """
        return GreetingService()


class ProbeError(Exception):
    """Signal a failure handled by builder exception configuration.

    The exception carries no payload beyond its probe identity.
    """


class ProbeMiddleware(BaseHTTPMiddleware):
    """Mark responses with a configurable probe header.

    The middleware proves builder-supplied middleware wraps routing.
    """

    def __init__(self, app: ASGIApp, *, header_value: str = "builder") -> None:
        """Store the downstream application and configured header value.

        Args:
            app: Downstream ASGI application.
            header_value: Header value written on every response.
        """
        super().__init__(app)
        self._header_value = header_value

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Add the probe header to the downstream response.

        Args:
            request: Incoming HTTP request.
            call_next: Downstream request handler.

        Returns:
            The downstream response carrying the probe header.
        """
        response = await call_next(request)
        response.headers["x-probe"] = self._header_value
        return response


async def greeting_route() -> dict[str, str]:
    """Return a deterministic greeting payload.

    Returns:
        The greeting payload served by the supplied router.
    """
    return {"message": "hello"}


async def failing_route() -> dict[str, str]:
    """Raise the probe exception handled by builder configuration.

    Returns:
        Never returns because the probe exception always raises.
    """
    raise ProbeError


async def probe_handler(request: Request, exception: Exception) -> JSONResponse:
    """Render the probe exception with a builder-supplied handler.

    Args:
        request: Request that raised the probe exception.
        exception: Probe exception being rendered.

    Returns:
        The probe response proving the handler was applied.
    """
    del request, exception
    return JSONResponse({"detail": "probe handled"}, status_code=HTTP_PROBE)


def test_configure_creates_application_and_builders_are_fluent(
    tmp_path: Path,
) -> None:
    """Compose an application through every fluent builder method.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application.configure(tmp_path)

    assert application.base_path == tmp_path.resolve()
    assert application.with_providers([]) is application
    assert application.with_routing(health=("/health",)) is application
    assert application.with_middleware(ProbeMiddleware) is application
    handlers = {ProbeError: probe_handler}
    assert application.with_exceptions(handlers) is application


def test_create_serves_supplied_router_health_and_providers(
    tmp_path: Path,
) -> None:
    """Serve builder routing, health paths, and provider services.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    router = Router()
    router.get("/greeting", greeting_route)
    application = (
        Application.configure(tmp_path)
        .with_providers([GreetingServiceProvider])
        .with_routing(api=router, health=("/health", "/up"))
    )

    with TestClient(application.create()) as client:
        greeting = client.get("/greeting")
        health = client.get("/health")
        up = client.get("/up")
        service = cast("GreetingService", application.make(GreetingService))

    assert greeting.status_code == HTTP_OK
    assert greeting.json() == {"message": "hello"}
    assert health.status_code == HTTP_OK
    assert health.json() == {"status": "ok"}
    assert up.status_code == HTTP_OK
    assert up.json() == {"status": "ok"}
    assert service.message() == "hello from the builder"


def test_create_applies_middleware_and_exception_handlers(
    tmp_path: Path,
) -> None:
    """Apply builder middleware and exception handlers in the kernel.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    router = Router()
    router.get("/greeting", greeting_route)
    router.get("/boom", failing_route)
    application = (
        Application.configure(tmp_path)
        .with_routing(api=router)
        .with_middleware(
            ProbeMiddleware, (ProbeMiddleware, {"header_value": "custom"})
        )
        .with_exceptions({ProbeError: probe_handler})
    )

    with TestClient(application.create()) as client:
        greeting = client.get("/greeting")
        failure = client.get("/boom")

    assert greeting.status_code == HTTP_OK
    assert greeting.headers["x-probe"] == "custom"
    assert failure.status_code == HTTP_PROBE
    assert failure.json() == {"detail": "probe handled"}


def test_create_returns_the_same_asgi_application(tmp_path: Path) -> None:
    """Return one cached HTTP kernel for repeated creation calls.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application.configure(tmp_path)

    assert application.create() is application.create()


def test_builder_rejects_invalid_declarations(tmp_path: Path) -> None:
    """Reject builder declarations that cannot be applied by the kernel.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application.configure(tmp_path)

    with pytest.raises(ValueError, match="absolute"):
        application.with_routing(health=("health",))
    with pytest.raises(TypeError, match="Middleware"):
        application.with_middleware(
            "not-middleware"  # type: ignore[arg-type]
        )
    with pytest.raises(TypeError, match="Exception handlers"):
        application.with_exceptions(
            {"nope": probe_handler}  # type: ignore[dict-item]
        )
    with pytest.raises(TypeError, match="Exception handlers"):
        application.with_exceptions(
            {ValueError: "nope"}  # type: ignore[dict-item]
        )
    with pytest.raises(TypeError, match="provider"):
        application.with_providers([object()])  # type: ignore[list-item]


@pytest.mark.anyio
async def test_console_kernel_loads_builder_commands_path(
    tmp_path: Path,
) -> None:
    """Load console declarations from the builder-supplied commands file.

    Args:
        tmp_path: Isolated application root with a custom commands file.
    """
    commands_file = tmp_path / "custom_console.py"
    commands_file.write_text(
        "from titancore.facades import Titan\n\n\n"
        "def ping() -> int:\n"
        '    """Return the probe exit status."""\n'
        "    return 7\n\n\n"
        'Titan.command("probe:ping", ping)\n',
        encoding="utf-8",
    )
    application = Application.configure(tmp_path).with_routing(
        commands=commands_file
    )

    kernel = ConsoleKernel(application)

    assert await kernel.run(["probe:ping"]) == PING_STATUS


def test_with_routing_rejects_invalid_commands_path(tmp_path: Path) -> None:
    """Reject commands declarations that are not string or path values.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application.configure(tmp_path)

    with pytest.raises(TypeError, match="Commands must be"):
        application.with_routing(commands=123)  # type: ignore[arg-type]


def test_create_serves_routes_from_builder_api_path(tmp_path: Path) -> None:
    """Load API declarations from the builder-supplied routes file.

    Args:
        tmp_path: Isolated application root with a custom routes file.
    """
    routes_path = tmp_path / "custom_api.py"
    routes_path.write_text(
        "from titancore.facades import Route\n\n\n"
        "async def custom() -> dict[str, str]:\n"
        '    """Return the custom-route payload."""\n'
        '    return {"route": "custom"}\n\n\n'
        'Route.get("/custom", custom)\n',
        encoding="utf-8",
    )
    application = Application.configure(tmp_path).with_routing(api=routes_path)

    with TestClient(application.create()) as client:
        response = client.get("/custom")

    assert response.status_code == HTTP_OK
    assert response.json() == {"route": "custom"}


def test_with_routing_rejects_invalid_api_declaration(
    tmp_path: Path,
) -> None:
    """Reject API declarations that are neither routers nor paths.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application.configure(tmp_path)

    with pytest.raises(TypeError, match="API routes must be"):
        application.with_routing(api=123)  # type: ignore[arg-type]
