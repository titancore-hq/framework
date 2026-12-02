"""Verify database service providers compose with FastAPI and container scopes.

This test exercises the provider boundary without opening a PostgreSQL socket.
"""

import pytest
from fastapi.testclient import TestClient
from tests.fixtures.database_models import Article, Author

from titancore import Application
from titancore.config import Repository
from titancore.database import (
    Database,
    DatabaseServiceProvider,
    DatabaseSession,
)
from titancore.facades import DB
from titancore.foundation.http import FromContainer, Kernel, inject

HTTP_OK = 200


@pytest.mark.integration
def test_database_service_provider_resolves_request_session() -> None:
    """Resolve a request session through the application's real service graph.

    The route needs no SQL call, so this lifecycle check works without a
    PostgreSQL server while still constructing the required async driver.
    """
    application = Application()
    application.register(
        DatabaseServiceProvider("postgresql://testuser@localhost/test")
    )
    kernel = Kernel(application)

    @kernel.asgi.get("/database")
    @inject
    async def database_status(
        session: FromContainer[DatabaseSession],
    ) -> dict[str, bool]:
        """Return whether the request dependency reached the route.

        Args:
            session: Request-scoped database facade resolved by the container.

        Returns:
            One marker indicating successful dependency resolution.
        """
        assert isinstance(session, DatabaseSession)
        assert await DB.database() is not None
        async with DB.session() as facade_session:
            assert isinstance(facade_session, DatabaseSession)
        return {"available": True}

    with TestClient(kernel.asgi) as client:
        response = client.get("/database")

    assert response.status_code == HTTP_OK
    assert response.json() == {"available": True}


@pytest.mark.integration
@pytest.mark.anyio
async def test_postgresql_query_runs_through_container_request_scope(
    postgres_database: Database,
    postgres_url: str,
) -> None:
    """Resolve and execute a real PostgreSQL query in a FastAPI request.

    The request-scoped session commits through the provider finalizer.
    """
    async with postgres_database.session() as session:
        author = await session.create(Author, name="Container integration")
        await session.create(
            Article,
            author_id=author.id,
            title="Request scoped query",
            embedding=[0.0, 1.0, 0.0],
        )

    application = Application()
    application.register(DatabaseServiceProvider(postgres_url))
    kernel = Kernel(application)

    @kernel.asgi.get("/articles")
    @inject
    async def articles(
        session: FromContainer[DatabaseSession],
    ) -> dict[str, list[str]]:
        """Return matching article titles from the injected session.

        Args:
            session: Request-scoped database facade resolved by the container.

        Returns:
            Titles matching the persisted test article.
        """
        found = await (
            session.query(Article).where("title", "Request scoped query").get()
        )
        return {"titles": [article.title for article in found]}

    with TestClient(kernel.asgi) as client:
        response = client.get("/articles")

    assert response.status_code == HTTP_OK
    assert response.json() == {"titles": ["Request scoped query"]}


@pytest.mark.integration
@pytest.mark.anyio
async def test_database_provider_reads_application_configuration(
    postgres_database: Database,
    postgres_url: str,
) -> None:
    """Execute SQL with the URL supplied through application configuration.

    The provider owns the engine even without constructor arguments.
    """
    async with postgres_database.session() as session:
        author = await session.create(Author, name="Configured provider")
    application = Application()
    application.instance(
        Repository, Repository({"database": {"url": postgres_url}})
    )
    application.register(DatabaseServiceProvider())
    async with application:
        database = await application.get(Database)
        async with database.session() as session:
            persisted = await session.find(Author, author.id)
            assert persisted is not None
            assert persisted.name == "Configured provider"
