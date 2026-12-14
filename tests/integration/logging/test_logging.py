"""Verify configured logging and exception handling across an ASGI request.

This declaration defines a documented Titancore boundary.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from titancore import Application
from titancore.foundation.http import Kernel
from titancore.logging import LogManager

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
HTTP_INTERNAL_SERVER_ERROR = 500
REQUEST_ERROR = "request failed"


def test_http_kernel_reports_unhandled_errors_to_configured_channel(
    tmp_path: Path,
) -> None:
    """Use the application logging config and handler for one failed request.

    This declaration defines a documented Titancore boundary.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "logging.yaml").write_text(
        "default: single\n"
        "channels:\n"
        "  single:\n"
        "    driver: single\n"
        "    path: storage/logs/http.log\n",
        encoding="utf-8",
    )
    application = Application(base_path=tmp_path)
    kernel = Kernel(application)

    @kernel.asgi.get("/failure")
    async def failure() -> None:
        """Raise an error for the framework exception boundary.

        This declaration defines a documented Titancore boundary.
        """
        raise ValueError(REQUEST_ERROR)

    asgi = kernel.asgi
    manager = application[LogManager]
    with TestClient(asgi, raise_server_exceptions=False) as client:
        response = client.get("/failure")

    assert response.status_code == HTTP_INTERNAL_SERVER_ERROR
    assert response.json() == {"detail": "Internal Server Error"}
    assert isinstance(manager, LogManager)
    with pytest.raises(RuntimeError, match="manager is closed"):
        manager.channel()
    log_path = tmp_path / "storage" / "logs" / "http.log"
    assert "request failed" in log_path.read_text(encoding="utf-8")
