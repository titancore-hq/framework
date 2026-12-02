"""Verify real application environment bootstrap composition.

This declaration defines a documented Titancore boundary.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from titancore import Application
from titancore.foundation.bootstrap import default_bootstrappers

if TYPE_CHECKING:
    from titancore.support import Env

pytestmark = [pytest.mark.integration, pytest.mark.architecture]


@pytest.mark.anyio
async def test_application_bootstrap_loads_environment_before_services(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Expose normalized dotenv values through the real application object.

    This declaration defines a documented Titancore boundary.
    """
    environment_file = tmp_path / ".env.integration"
    environment_file.write_text(
        "TITANCORE_FEATURE=true\nTITANCORE_LABEL=from-file\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TITANCORE_LABEL", "from-process")

    application = Application(base_path=tmp_path).load_environment_from(
        ".env.integration"
    )
    application.bootstrap_with(default_bootstrappers())

    async with application:
        assert application.has_been_bootstrapped()
        environment = cast("Env", application["env"])
        assert environment.boolean("TITANCORE_FEATURE") is True
        assert environment.string("TITANCORE_LABEL") == "from-process"
        assert application.services is not None


@pytest.mark.anyio
async def test_application_async_context_closes_services_once(
    tmp_path: Path,
) -> None:
    """Pair the real ASGI application lifecycle with container shutdown.

    This declaration defines a documented Titancore boundary.
    """
    application = Application(base_path=tmp_path)

    async with application:
        assert application.services is not None

    await application.shutdown()
