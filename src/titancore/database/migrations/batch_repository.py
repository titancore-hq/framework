"""Record invocation metadata inside Alembic's existing transaction.

The native version ledger remains authoritative for applied revision heads.
"""

from alembic.runtime.migration import MigrationInfo
from sqlalchemy import (
    Column,
    Connection,
    Integer,
    MetaData,
    String,
    Table,
    delete,
    func,
    insert,
    select,
)


class BatchRepository:
    """Attach successful invocation numbers to native revision applications.

    A transaction-scoped PostgreSQL advisory lock serializes schema changes.
    """

    def __init__(self, connection: Connection) -> None:
        """Select the connection's current schema and native transaction.

        Args:
            connection: Existing Alembic transaction connection.
        """
        self._connection = connection
        schema = str(connection.scalar(select(func.current_schema())))
        connection.execute(
            select(
                func.pg_advisory_xact_lock(
                    func.hashtextextended(schema + ":titancore:migrations", 0)
                )
            )
        )
        self._table = Table(
            "titancore_migration_batches",
            MetaData(),
            Column("revision", String(255), primary_key=True),
            Column("batch", Integer(), nullable=False),
            schema=schema,
        )
        self._table.create(connection, checkfirst=True)
        latest = connection.scalar(select(func.max(self._table.c.batch)))
        self._batch = int(latest or 0) + 1

    def record(self, step: MigrationInfo) -> None:
        """Record or remove metadata after native version bookkeeping.

        Args:
            step: Alembic's applied upgrade or downgrade step.
        """
        if step.is_upgrade:
            for revision in step.up_revision_ids:
                self._connection.execute(
                    insert(self._table).values(
                        revision=revision, batch=self._batch
                    )
                )
        else:
            self._connection.execute(
                delete(self._table).where(
                    self._table.c.revision.in_(step.up_revision_ids)
                )
            )

    def latest(self) -> tuple[str, ...]:
        """Read revisions belonging to the last successful invocation.

        Returns:
            Native revision identifiers, or an empty tuple.
        """
        latest = select(func.max(self._table.c.batch)).scalar_subquery()
        return tuple(
            self._connection.scalars(
                select(self._table.c.revision).where(
                    self._table.c.batch == latest
                )
            )
        )


__all__: list[str] = []
