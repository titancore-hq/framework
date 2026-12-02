"""Run the application's Alembic environment using native transactions.

Configuration is supplied by the existing database lifecycle owner.
"""

from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool


def run_environment() -> None:
    """Apply revisions within a committed native engine transaction.

    Namespace the revision table to the configured PostgreSQL search path.
    """
    engine = create_engine(
        context.config.get_main_option("sqlalchemy.url") or "",
        poolclass=NullPool,
    )
    try:
        with engine.begin() as connection:
            context.configure(
                connection=connection,
                target_metadata=context.config.attributes.get(
                    "target_metadata"
                ),
                version_table_schema=connection.scalar(
                    text("SELECT current_schema()")
                ),
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


__all__ = ["run_environment"]
