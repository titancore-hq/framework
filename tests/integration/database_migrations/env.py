"""Run async Alembic migrations against the test PostgreSQL database.

The standard Alembic command runner owns migration versioning and execution.
"""

from __future__ import annotations

import asyncio

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from titancore.database import Model

config = context.config
target_metadata = Model.metadata


def _run_migrations(connection: Connection) -> None:
    """Run one Alembic migration transaction on a synchronous connection.

    Args:
        connection: Connection adapted from the async Psycopg engine.
    """
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    """Create an async engine and run Alembic's synchronous migration body.

    Alembic keeps migration versioning and operations in its command layer.
    """
    raw_section = config.get_section(config.config_ini_section)
    if raw_section is None:
        message = "Alembic configuration section is missing."
        raise RuntimeError(message)
    connectable = async_engine_from_config(
        raw_section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    try:
        async with connectable.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    """Start Alembic's async migration execution on its worker thread.

    Alembic command tests call this module outside the application event loop.
    """
    asyncio.run(_run_async_migrations())


run_migrations_online()
