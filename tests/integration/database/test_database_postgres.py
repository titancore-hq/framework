"""Exercise PostgreSQL CRUD, async Psycopg, and pgvector integration.

The tests use Alembic to prepare a real PostgreSQL schema and the framework's
fluent API for all application-level database operations.
"""

import pytest
from tests.fixtures.database_models import Article, Author

from titanspan.database import Database

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
EXPECTED_ARTICLES = 2
EXPECTED_REMAINING_ARTICLES = 1
ABORT_MESSAGE = "abort unit of work"
AUTHOR_ID = 1
FIRST_ARTICLE_ID = 1
SECOND_ARTICLE_ID = 2


async def test_fluent_api_persists_relations_and_vector_search(
    postgres_database: Database,
) -> None:
    """Persist models, eager-load relations, and rank vector neighbors.

    The nearest result proves pgvector types are registered on async driver
    connections, and CRUD terminals share one transaction boundary.
    """
    async with postgres_database.session() as session:
        author = await session.create(Author, name="Ada")
        await session.create(
            Article,
            author_id=author.id,
            title="Closest vector",
            embedding=[1.0, 0.0, 0.0],
        )
        await session.create(
            Article,
            author_id=author.id,
            title="Other vector",
            embedding=[0.0, 1.0, 0.0],
        )

    async with postgres_database.session() as session:
        nearest = await (
            session.query(Article)
            .with_relations("author")
            .nearest_to("embedding", [1.0, 0.0, 0.0])
            .limit(1)
            .first()
        )
        assert nearest is not None
        assert nearest.title == "Closest vector"
        assert nearest.author.name == "Ada"

        assert (
            await session.query(Article).where("author_id", AUTHOR_ID).count()
            == EXPECTED_ARTICLES
        )
        assert not await (
            session.query(Article).where("title", "Missing").exists()
        )
        changed = await (
            session.query(Article)
            .where("title", "Other vector")
            .update(title="Updated vector")
        )
        assert changed == 1

        updated = await session.find(Article, SECOND_ARTICLE_ID)
        assert updated is not None
        assert updated.title == "Updated vector"
        assert await session.query(Article).where_null("title").count() == 0
        assert (
            await session.query(Article).where_not_null("title").count()
            == EXPECTED_ARTICLES
        )
        assert (
            await session.query(Article).where("id", FIRST_ARTICLE_ID).delete()
            == FIRST_ARTICLE_ID
        )

        remaining = await session.query(Article).order_by("id").offset(0).get()
        assert len(remaining) == EXPECTED_REMAINING_ARTICLES
        assert await session.query(Article).delete() == 1
        author = await session.find(Author, AUTHOR_ID)
        assert author is not None
        await session.delete(author)


async def test_database_session_rolls_back_when_application_code_fails(
    postgres_database: Database,
) -> None:
    """Roll back the entire unit of work after an application exception.

    Subsequent sessions do not observe the model flushed by the failed block.
    """
    with pytest.raises(RuntimeError, match=ABORT_MESSAGE):
        await _raise_during_transaction(postgres_database)

    async with postgres_database.session() as session:
        assert (
            await session.query(Author).where("name", "Rolled back").count()
            == 0
        )


async def _raise_during_transaction(database: Database) -> None:
    """Flush test records and abort the surrounding transaction.

    Args:
        database: PostgreSQL adapter whose unit of work should roll back.
    """
    async with database.session() as session:
        author = await session.create(Author, name="Rolled back")
        await session.create(
            Article,
            author_id=author.id,
            title="Rolled back article",
            embedding=[0.0, 0.0, 1.0],
        )
        raise RuntimeError(ABORT_MESSAGE)
