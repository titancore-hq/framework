"""Run Alembic migrations inside native PostgreSQL transactions.

The environment may borrow an already active maintenance connection.
"""

from collections.abc import Collection, Mapping

from alembic import context
from alembic.runtime.migration import MigrationContext, MigrationInfo
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.pool import NullPool

from titancore.database.migrations.batch_repository import BatchRepository


def _run(connection: Connection) -> None:
    """Configure native revision execution on an existing transaction.

    Args:
        connection: Connection owned by the maintenance caller.
    """
    repository = (
        BatchRepository(connection)
        if context.config.attributes.get("titancore_batches")
        else None
    )

    def record(
        ctx: MigrationContext,
        step: MigrationInfo,
        heads: Collection[object],
        run_args: Mapping[str, object],
    ) -> None:
        """Record invocation metadata after native version application.

        Args:
            ctx: Native revision execution context.
            step: Successfully applied native revision step.
            heads: Current native revision heads.
            run_args: Native invocation arguments.
        """
        del ctx, heads, run_args
        if repository is not None:
            repository.record(step)

    context.configure(
        connection=connection,
        target_metadata=context.config.attributes.get("target_metadata"),
        version_table_schema=connection.scalar(text("SELECT current_schema()")),
        on_version_apply=record,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_environment() -> None:
    """Apply revisions within a committed native engine transaction.

    Namespace revision and invocation metadata to the selected schema.
    """
    borrowed = context.config.attributes.get("connection")
    if isinstance(borrowed, Connection):
        _run(borrowed)
        return
    engine = create_engine(
        context.config.get_main_option("sqlalchemy.url") or "",
        poolclass=NullPool,
    )
    try:
        with engine.begin() as connection:
            _run(connection)
    finally:
        engine.dispose()


__all__ = ["run_environment"]
