"""Compose application seeders through the canonical container.

Seeders retain application data and transaction policy.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

# The resolver evaluates inherited seeder constructor annotations.
from titancore.contracts.container import (
    Container as ContainerContract,  # noqa: TC001
)


class Seeder(ABC):
    """Resolve and execute application seeders sequentially.

    Register seeder classes through existing application providers.
    """

    def __init__(self, container: ContainerContract) -> None:
        """Retain the existing dependency resolver.

        Args:
            container: Application-owned service container.
        """
        self._container = container
        self._called: set[type[Seeder]] = set()

    @abstractmethod
    async def run(self) -> object:
        """Execute the application's data declaration.

        Applications own idempotency and transaction boundaries.
        """
        ...

    async def call(self, *seeders: type[Seeder]) -> None:
        """Resolve and run declared seeders in order.

        Args:
            seeders: Registered application seeder classes.
        """
        for seeder in seeders:
            await (await self._container.get(seeder)).run()

    async def call_once(self, *seeders: type[Seeder]) -> None:
        """Run each selected seeder once after successful completion.

        Args:
            seeders: Registered application seeder classes.
        """
        for seeder in seeders:
            if seeder not in self._called:
                await self.call(seeder)
                self._called.add(seeder)


__all__ = ["Seeder"]
