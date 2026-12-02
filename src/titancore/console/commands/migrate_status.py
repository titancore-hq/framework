"""Display native applied migration heads.

Revision bookkeeping remains in Alembic's version table.
"""

import sys
from typing import ClassVar

from titancore.console.commands.migrate import MigrateCommand


class MigrateStatusCommand(MigrateCommand):
    """Read migration state without altering application tables.

    An empty history prints an explicit status.
    """

    signature: ClassVar[str] = "migrate:status"
    description: ClassVar[str] = "Show applied migration revisions."

    async def handle(self) -> int:
        """Print safe revision identifiers.

        Returns:
            Successful process exit status.
        """
        revisions = await self.migrator.status()
        sys.stdout.write(
            ("\n".join(revisions) if revisions else "No migrations applied.")
            + "\n"
        )
        return 0


__all__ = ["MigrateStatusCommand"]
