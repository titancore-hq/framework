"""Verify post-commit publication through real PostgreSQL transactions.

Rollback and cancellation must never publish queued application work.
"""

import pytest

from titancore.database import Database

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_after_commit(postgres_database: Database) -> None:
    """Publish only after the native unit of work succeeds.

    Args:
        postgres_database: Real PostgreSQL resource.
    """
    published: list[str] = []

    async def publish() -> None:
        """Record successful publication after transaction closure.

        No additional transaction state is retained.
        """
        published.append("committed")

    async with postgres_database.session() as session:
        session.after_commit(publish)
        assert not published
    assert published == ["committed"]

    async def rollback() -> None:
        """Abort a native transaction before publication.

        The pending callback must be discarded.
        """
        async with postgres_database.session() as session:
            session.after_commit(publish)
            raise RuntimeError

    with pytest.raises(RuntimeError):
        await rollback()
    assert published == ["committed"]
