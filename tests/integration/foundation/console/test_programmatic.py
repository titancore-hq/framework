"""Verify repeated and nested commands share the active application.

Programmatic calls must not shut down borrowed HTTP or application scopes.
"""

import pytest

from titancore import Application
from titancore.facades import Artisan
from titancore.foundation.console import Kernel

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_programmatic_nested_commands() -> None:
    """Run native parser callbacks repeatedly within one application.

    The application remains usable until its owning context exits.
    """
    application = Application()
    kernel = Kernel(application)
    calls: list[str] = []

    def inner(value: str) -> int:
        """Record a parsed callback argument.

        Args:
            value: Native positional input.
        """
        calls.append(value)
        return 0

    async def outer() -> int:
        """Invoke another command through the scoped facade.

        Returns:
            The nested command exit status.
        """
        return await Artisan.call(["inner", "nested"])

    kernel.command("inner {value}", inner)
    kernel.command("outer", outer)
    async with application:
        assert await kernel.call(["inner", "first"]) == 0
        assert await kernel.call(["outer"]) == 0
        assert await kernel.call(["--help"]) == 0
        assert application.is_booted()
    assert calls == ["first", "nested"]
