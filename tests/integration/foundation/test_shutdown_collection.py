"""Verify explicit collection follows owned resource cleanup.

Repeated shutdown must not collect again or rerun finalizers.
"""

from collections.abc import AsyncIterator

import pytest

from titancore import Application
from titancore.container import Provider, Scope
from titancore.foundation.bootstrap import default_bootstrappers

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_shutdown_collects_after_resources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Collect only after native service finalizers finish.

    Args:
        monkeypatch: Observe the shutdown boundary without replacing cleanup.
    """
    phases: list[str] = []

    async def provide_value() -> AsyncIterator[str]:
        """Retain a resource until application shutdown.

        Yields:
            An application-scoped value.
        """
        try:
            yield "value"
        finally:
            phases.append("released")

    def collect() -> int:
        """Observe the collector's lifecycle placement.

        Returns:
            A synthetic collection count for this ordering test only.
        """
        phases.append("collected")
        return 0

    monkeypatch.setattr(
        "titancore.foundation.application.collect_garbage", collect
    )
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    provider = Provider()
    provider.provide_service(provide_value, scope=Scope.APP)
    application.register(provider)
    async with application:
        assert await application.get(str) == "value"
        assert not phases
    await application.shutdown()
    assert phases == ["released", "collected"]
