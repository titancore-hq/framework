"""Verify abort helpers raise structured HTTP failures.

Abort helpers terminate request handling with the expected HTTP
exception rendered by the exception-handler bootstrapper defaults.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from titancore import Application
from titancore.http import HttpException, abort, abort_if, abort_unless
from titancore.routing import Router

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.unit
HTTP_NOT_FOUND = 404
HTTP_TEAPOT = 418


def test_abort_raises_http_exception_with_status_and_detail() -> None:
    """Raise the expected failure carrying status, detail, and headers.

    Custom headers travel with the raised HTTP exception.
    """
    with pytest.raises(HttpException) as failure:
        abort(HTTP_TEAPOT, "teapot", headers={"x-probe": "abort"})

    assert failure.value.status_code == HTTP_TEAPOT
    assert failure.value.detail == "teapot"
    assert failure.value.headers == {"x-probe": "abort"}


def test_abort_defaults_to_not_found() -> None:
    """Abort with the conventional not-found status by default.

    The raised exception carries the not-found status code.
    """
    with pytest.raises(HttpException) as failure:
        abort()

    assert failure.value.status_code == HTTP_NOT_FOUND


def test_abort_if_and_unless_only_raise_when_triggered() -> None:
    """Trigger aborts conditionally and pass through otherwise.

    Non-triggering calls return ``None`` without raising.
    """
    assert abort_if(False, 403, "denied") is None
    assert abort_unless(True, 403, "denied") is None

    with pytest.raises(HttpException, match="denied"):
        abort_if(True, 403, "denied")
    with pytest.raises(HttpException, match="denied"):
        abort_unless(False, 403, "denied")


def test_aborted_route_renders_structured_response(tmp_path: Path) -> None:
    """Render abort failures through the kernel handler defaults.

    Args:
        tmp_path: Isolated application root for the composed application.
    """

    async def teapot() -> dict[str, str]:
        """Abort the request with a probe failure.

        Returns:
            Never returns because abort always raises.
        """
        abort(HTTP_TEAPOT, "teapot")

    router = Router()
    router.get("/teapot", teapot)
    application = Application.configure(tmp_path).with_routing(api=router)

    with TestClient(application.create()) as client:
        response = client.get("/teapot")

    assert response.status_code == HTTP_TEAPOT
    assert response.json() == {"detail": "teapot"}
