"""Reverse an explicit number of native Alembic revisions.

Revision downgrade definitions remain application-owned.
"""

from typing import ClassVar

from titancore.console.commands.migrate import MigrateCommand


class MigrateRollbackCommand(MigrateCommand):
    """Roll back native migration steps.

    The command changes only the selected application's migration history.
    """

    signature: ClassVar[str] = "migrate:rollback {--step=0}"
    description: ClassVar[str] = "Roll back application migrations."

    async def handle(self) -> int:
        """Reverse the requested number of revisions.

        Returns:
            Successful process exit status.
        """
        steps = int(str(self.option("step")))
        if steps == 0:
            await self.migrator.rollback_batch()
        else:
            await self.migrator.rollback(steps)
        return 0


__all__ = ["MigrateRollbackCommand"]
