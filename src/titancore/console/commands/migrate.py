"""Run application migrations through the native Alembic adapter.

The application retains its migration definitions.
"""

from typing import ClassVar

from titancore import Application
from titancore.console import Command
from titancore.database import Database
from titancore.database.migrations import Migrator


class MigrateCommand(Command):
    """Apply outstanding application revisions.

    The existing database owns connection configuration.
    """

    signature: ClassVar[str] = "migrate"
    description: ClassVar[str] = "Apply application database migrations."

    def __init__(self, application: Application, database: Database) -> None:
        """Compose the native migration adapter.

        Args:
            application: Trusted application path owner.
            database: Existing PostgreSQL resource.
        """
        self.migrator = Migrator(
            database, application.path("database/migrations")
        )

    async def handle(self) -> int:
        """Upgrade the application's native migration history.

        Returns:
            Successful process exit status.
        """
        await self.migrator.migrate()
        return 0


__all__ = ["MigrateCommand"]
