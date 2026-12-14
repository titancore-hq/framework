"""Verify default HTTP exception handlers register through bootstrap.

The mapping lives in the application container so the HTTP kernel
applies framework defaults merged with builder-supplied handlers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from titancore import Application
from titancore.auth.exceptions import AuthenticationError
from titancore.authorization.exceptions import AuthorizationError
from titancore.foundation.bootstrap import (
    LoadConfiguration,
    LoadEnvironmentVariables,
    LoadLogging,
    RegisterProviders,
    default_bootstrappers,
)
from titancore.http.exceptions import HttpException, RequestParsingError
from titancore.routing import Router
from titancore.validation.exceptions import ValidationError

if TYPE_CHECKING:
    from pathlib import Path

    from starlette.requests import Request
    from starlette.types import ExceptionHandler

pytestmark = pytest.mark.unit
HTTP_PROBE = 418


class ProbeError(Exception):
    """Signal a failure handled by builder exception configuration.

    The exception carries no payload beyond its probe identity.
    """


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


async def failing_route() -> dict[str, str]:
    """Raise the probe exception handled by builder configuration.

    Returns:
        Never returns because the probe exception always raises.
    """
    raise ProbeError


def test_default_bootstrap_registers_exception_handlers(
    tmp_path: Path,
) -> None:
    """Register the framework HTTP exception handler mapping.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application(base_path=tmp_path)
    application.bootstrap_with(default_bootstrappers())

    handlers = cast(
        "dict[type[Exception], ExceptionHandler]",
        application.make("exception_handlers"),
    )

    assert set(handlers) == {
        AuthenticationError,
        AuthorizationError,
        HttpException,
        RequestParsingError,
        ValidationError,
        Exception,
    }
    assert all(callable(handler) for handler in handlers.values())


def test_kernel_applies_custom_handlers_without_defaults(
    tmp_path: Path,
) -> None:
    """Apply builder handlers when the defaults bootstrapper is omitted.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    router = Router()
    router.get("/boom", failing_route)
    application = (
        Application.configure(tmp_path)
        .with_routing(api=router)
        .with_exceptions({ProbeError: probe_handler})
    )
    application.bootstrap_with(
        (
            LoadEnvironmentVariables,
            LoadConfiguration,
            LoadLogging,
            RegisterProviders,
        )
    )

    with TestClient(application.create()) as client:
        response = client.get("/boom")

    assert response.status_code == HTTP_PROBE
    assert response.json() == {"detail": "probe handled"}
