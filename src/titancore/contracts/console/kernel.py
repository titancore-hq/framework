"""Describe console command registration for application declarations.

The concrete kernel owns parsing and application lifecycle.
"""

from collections.abc import Callable, Sequence
from typing import Protocol


class Kernel(Protocol):
    """Declare callbacks without a second application service container.

    Argument handling remains native to the console implementation.
    """

    def command(self, name: str, callback: Callable[..., object]) -> None:
        """Register one callback through the active native parser.

        Args:
            name: Public command name.
            callback: Application callback with container-injectable parameters.
        """
        ...

    async def call(self, arguments: str | Sequence[str] | None = None) -> int:
        """Execute a command inside an already active application.

        Args:
            arguments: Command text or native command arguments.
        """
        ...

    async def run(self, arguments: str | Sequence[str] | None = None) -> int:
        """Execute a selected console command.

        Args:
            arguments: Command text or arguments without the executable name.
        """
        ...


__all__ = ["Kernel"]
