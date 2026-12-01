"""Define the public database adapter contract.

The protocol keeps facades independent from concrete database infrastructure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager
    from pathlib import Path

    from alembic.config import Config

    from titanspan.contracts.database.session import DatabaseSession


@runtime_checkable
class Database(Protocol):
    """Represent the application-owned async database adapter.

    Concrete implementations may use SQLAlchemy and Psycopg internally.
    """

    def session(self) -> AbstractAsyncContextManager[DatabaseSession]:
        """Open one committing or rolling-back unit of work.

        The context manager owns one transaction boundary.
        """
        ...

    def migration_config(self, *, script_location: str | Path) -> Config:
        """Create an Alembic configuration for the adapter.

        The script location is supplied by the application.
        """
        ...

    async def dispose(self) -> None:
        """Release the adapter's engine and pool resources.

        Repeated disposal remains safe for application shutdown.
        """
        ...


__all__ = ["Database"]
