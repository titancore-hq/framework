"""Reverse an explicit number of native Alembic revisions.

Revision downgrade definitions remain application-owned.
"""

from typing import ClassVar

from titancore.console.commands.migrate import MigrateCommand


class MigrateRollbackCommand(MigrateCommand):
    """Roll back native migration steps.

    The command changes only the selected application's migration history.
    """

    signature: ClassVar[str] = "migrate:rollback {--step=1}"
    description: ClassVar[str] = "Roll back application migrations."

    async def handle(self) -> int:
        """Reverse the requested number of revisions.

        Returns:
            Successful process exit status.
        """
        await self.migrator.rollback(int(str(self.option("step"))))
        return 0


__all__ = ["MigrateRollbackCommand"]
