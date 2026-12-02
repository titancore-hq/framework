"""Verify configuration loading through the real application boundary.

The integration test uses FastAPI lifespan and container context resolution.
"""

from http import HTTPStatus
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from titancore import Application
from titancore.config import Repository
from titancore.foundation.http import FromContainer, Kernel, inject

pytestmark = pytest.mark.integration


def test_application_loads_yaml_into_injected_config_repository(
    tmp_path: Path,
) -> None:
    """Load YAML groups before a request resolves the config repository.

    This verifies bootstrap, ASGI lifespan, and native container wiring.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(
        "name: Integrated Titancore\n",
        encoding="utf-8",
    )
    application = Application(base_path=tmp_path)
    kernel = Kernel(application)

    @kernel.asgi.get("/config")
    @inject
    async def config(
        repository: FromContainer[Repository],
    ) -> dict[str, str]:
        """Return the configured application name.

        Args:
            repository: Application configuration resolved by the container.

        Returns:
            The configured application name.
        """
        return {"name": repository.string("app.name")}

    with TestClient(kernel.asgi) as client:
        response = client.get("/config")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"name": "Integrated Titancore"}
