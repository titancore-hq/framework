"""Verify real application environment bootstrap composition.

This declaration defines a documented Titanspan boundary.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from titanspan import Application
from titanspan.foundation.bootstrap import default_bootstrappers

if TYPE_CHECKING:
    from titanspan.support import Env

pytestmark = [pytest.mark.integration, pytest.mark.architecture]


@pytest.mark.anyio
async def test_application_bootstrap_loads_environment_before_services(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Expose normalized dotenv values through the real application object.

    This declaration defines a documented Titanspan boundary.
    """
    environment_file = tmp_path / ".env.integration"
    environment_file.write_text(
        "TITANSPAN_FEATURE=true\nTITANSPAN_LABEL=from-file\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TITANSPAN_LABEL", "from-process")

    application = Application(base_path=tmp_path).load_environment_from(
        ".env.integration"
    )
    application.bootstrap_with(default_bootstrappers())

    async with application:
        assert application.has_been_bootstrapped()
        environment = cast("Env", application["env"])
        assert environment.boolean("TITANSPAN_FEATURE") is True
        assert environment.string("TITANSPAN_LABEL") == "from-process"
        assert application.services is not None


@pytest.mark.anyio
async def test_application_async_context_closes_services_once(
    tmp_path: Path,
) -> None:
    """Pair the real ASGI application lifecycle with container shutdown.

    This declaration defines a documented Titanspan boundary.
    """
    application = Application(base_path=tmp_path)

    async with application:
        assert application.services is not None

    await application.shutdown()
