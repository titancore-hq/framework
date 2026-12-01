"""Verify configuration loading through the real application boundary.

The integration test uses FastAPI lifespan and Dishka context resolution.
"""

from http import HTTPStatus
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from titanspan import Application
from titanspan.config import Repository
from titanspan.dependencies import FromDishka, inject
from titanspan.foundation.http import Kernel

pytestmark = pytest.mark.integration


def test_application_loads_yaml_into_injected_config_repository(
    tmp_path: Path,
) -> None:
    """Load YAML groups before a request resolves the config repository.

    This verifies bootstrap, ASGI lifespan, and native Dishka context wiring.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(
        "name: Integrated Titanspan\n",
        encoding="utf-8",
    )
    application = Application(base_path=tmp_path)
    kernel = Kernel(application)

    @kernel.asgi.get("/config")
    @inject
    async def config(
        repository: FromDishka[Repository],
    ) -> dict[str, str]:
        """Return the configured application name.

        Args:
            repository: Application configuration resolved by Dishka.

        Returns:
            The configured application name.
        """
        return {"name": repository.string("app.name")}

    with TestClient(kernel.asgi) as client:
        response = client.get("/config")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"name": "Integrated Titanspan"}
