"""Compose seeders through the framework seeder API.

Product seeder definitions remain separate from console orchestration.
"""

from tests.fixtures.record_seeder import RecordSeeder

from titancore.database.seeder import Seeder


class RootSeeder(Seeder):
    """Invoke registered fixture seeders in order.

    No second dependency or seeder registry is created.
    """

    async def run(self) -> None:
        """Delegate the actual fixture data declaration.

        The base seeder owns container resolution.
        """
        await self.call_once(RecordSeeder)


__all__ = ["RootSeeder"]
