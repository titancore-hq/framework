"""Declare one account seeder for real console integration.

The product definition uses framework factories and database services.
"""

from tests.fixtures.account_factory import AccountFactory

from titancore.database import Database
from titancore.database.seeder import Seeder


class RecordSeeder(Seeder):
    """Create one independent inactive fixture account.

    Container and transaction ownership remain in the framework.
    """

    async def run(self) -> None:
        """Resolve persistence through the canonical application container.

        Generated defaults deliberately cannot authenticate.
        """
        database = await self._container.get(Database)
        await AccountFactory().create(database)


__all__ = ["RecordSeeder"]
