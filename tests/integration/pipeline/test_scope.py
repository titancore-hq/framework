"""Verify pipeline class stages use the active Dishka scope.

Each execution receives services from its application container.
"""

import pytest

from titanspan.foundation import Application
from titanspan.pipeline import pipeline

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class Prefix:
    """Provide a dependency for a pipeline stage.

    Dishka constructs this once within the application.
    """

    value = "ready: "


class Label:
    """Format a value using an injected dependency.

    The pipeline resolves this stage through the execution scope.
    """

    def __init__(self, prefix: Prefix) -> None:
        """Retain the application-owned prefix.

        Args:
            prefix: Service resolved by Dishka.
        """
        self.prefix = prefix

    def handle(self, value: str) -> str:
        """Add the configured prefix to the input value.

        Args:
            value: Input to format.

        Returns:
            The formatted value.
        """
        return self.prefix.value + value


async def test_class_stage_resolves_in_application_scope() -> None:
    """Resolve a class stage and its constructor dependency through Dishka.

    Both sync and async pipeline execution use the same scope.
    """
    app = Application().singleton(Prefix).scoped(Label)
    async with app, app.scope() as scope:
        assert pipeline("item", container=scope).through(
            [Label]
        ).then_return() == ("ready: item")
        result = (
            await pipeline("item", container=scope)
            .through([Label])
            .then_return_async()
        )
        assert result == "ready: item"
