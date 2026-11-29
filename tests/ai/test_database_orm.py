"""Exercise declarative models with a real PostgreSQL database.

The smoke profile installs PostgreSQL and its vector extension.
"""

from asyncio import create_task, gather
from collections.abc import AsyncIterator
from http import HTTPStatus
from os import environ

import pytest
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import ForeignKey, event, inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column, relationship

from titanspan import Application
from titanspan.container import FromDishka, inject
from titanspan.database import DatabaseProvider
from titanspan.database.orm import Model
from titanspan.database.vector import Vector
from titanspan.facades import DB

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class User(Model):
    """Describe a user with native SQLAlchemy mapping.

    A user can have multiple documents in the same database.
    """

    __tablename__ = "orm_users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    nickname: Mapped[str | None]
    active: Mapped[bool] = mapped_column(default=True)
    documents: Mapped[list["Document"]] = relationship(back_populates="user")


class Document(Model):
    """Describe a document with an application-supplied vector.

    PostgreSQL owns the vector similarity calculation.
    """

    __tablename__ = "orm_documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    user_id: Mapped[int] = mapped_column(ForeignKey("orm_users.id"))
    user: Mapped[User] = relationship(back_populates="documents")
    embedding: Mapped[list[float]] = mapped_column(Vector(2))


@pytest.fixture
async def sessions() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Create the smoke schema with the application engine.

    Return native sessions tied to the application-owned connection pool.
    """
    url = environ["TITANSPAN_SMOKE_POSTGRES"].replace(
        "postgresql:",
        "postgresql+psycopg:",
    )
    async with Application(providers=(DatabaseProvider(url),)) as app:
        engine = await app.services.get(AsyncEngine)
        async with engine.begin() as connection:
            await connection.execute(
                text("CREATE EXTENSION IF NOT EXISTS vector"),
            )
            await connection.run_sync(Model.metadata.create_all)
        try:
            yield await app.services.get(async_sessionmaker[AsyncSession])
        finally:
            async with engine.begin() as connection:
                await connection.run_sync(Model.metadata.drop_all)


async def test_orm_queries_and_native_relationships(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    """Create and query models and verify native eager loading.

    Bound values, ordering, limits, and vector distance compose together.
    """
    async with DB.scope(sessions), DB.transaction():
        beta = await User.create(name="Beta")
        alpha = await User.create(name="Alpha")
        await User.create(name="Inactive", active=False)
        await Document.create(title="Near", user_id=alpha.id, embedding=[1, 0])
        await Document.create(title="Far", user_id=alpha.id, embedding=[0, 1])
        assert await User.find(beta.id) is beta
        alpha.name = "Ada"
        await alpha.save()

    async with DB.scope(sessions):
        users = await (
            User.where(User.active, True)
            .where_in("name", ["Ada", "Beta"])
            .order_by(User.name)
            .offset(0)
            .limit(1)
            .with_("documents")
            .get()
        )
        assert [user.name for user in users] == ["Ada"]
        assert {document.title for document in users[0].documents} == {
            "Near",
            "Far",
        }
        assert "documents" not in inspect(users[0]).unloaded
        nearest = await Document.query().nearest("embedding", [1, 0]).first()
        assert nearest is not None
        assert nearest.title == "Near"


async def test_transactions_rollback_and_isolate_tasks(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    """Keep model changes in the ambient transaction until it commits.

    A child task must enter its own session scope.
    """
    async with DB.scope(sessions):
        with pytest.raises(ValueError, match="rollback"):
            await _roll_back()

        async with DB.transaction():
            user = await User.create(name="Keep")
            sessions_reference = await DB.session()
            with pytest.raises(RuntimeError, match="session scope"):
                await create_task(DB.session())
            left, right = await gather(
                _open_task_session(sessions),
                _open_task_session(sessions),
            )
            assert left is not right
            assert await DB.session() is sessions_reference

    async with DB.scope(sessions), DB.transaction():
        assert await DB.session() is not sessions_reference
        with pytest.raises(ValueError, match="rollback"):
            await _roll_back()
        assert not await User.where("name", "Discard").exists()
        reloaded = await User.find(user.id)
        assert reloaded is not None
        await reloaded.delete()
        assert await User.query().count() == 0


async def _open_task_session(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncSession:
    """Exercise an independent native session in a child task.

    Return the scoped session so the caller can compare identities.
    """
    async with DB.scope(factory) as session:
        assert await DB.session() is session
        assert await session.scalar(text("SELECT 1")) == 1
        return session


async def _roll_back() -> None:
    """Raise after a flushed write in a native transaction.

    SQLAlchemy must roll back the write when the transaction exits.
    """
    async with DB.transaction():
        await User.create(name="Discard")
        message = "rollback"
        raise ValueError(message)


async def test_bulk_queries_respect_the_selection(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    """Apply native bulk writes to the specified order and limits.

    Test predicate validation, primary keys, and native parameters.
    """
    async with DB.scope(sessions), DB.transaction():
        first = await User.create(name="A")
        other = await User.create(name="B", nickname="present")
        last = await User.create(name="C")
        selected = User.where("id", first.id, ">=")
        assert await selected.find((first.id,)) is first
        assert await selected.find(0) is None
        with pytest.raises(ValueError, match="primary key"):
            await selected.find((first.id, other.id))

        updated = (
            await User.query()
            .order_by(
                "id",
                descending=True,
            )
            .limit(1)
            .update(name="Changed")
        )
        assert updated == 1
        assert last.name == "Changed"
        deleted = await (
            User.query().where_null("nickname").order_by("id").limit(1).delete()
        )
        assert deleted == 1
        assert await User.find(first.id) is None
        assert {user.name for user in await User.all()} == {"B", "Changed"}
        eager = await User.with_("documents").order_by("id").get()
        assert [user.id for user in eager] == [other.id, last.id]

    name = "O'Brien"
    statement = User.where("name", name).statement
    assert name not in str(statement)
    assert name in statement.compile().params.values()
    with pytest.raises(ValueError, match="Unknown mapped column"):
        User.where("missing", 1)
    with pytest.raises(ValueError, match="Unknown mapped column"):
        User.where(Document.id, 1)
    with pytest.raises(ValueError, match="comparison operator"):
        User.where("id", 1, "like")
    with pytest.raises(ValueError, match="Unknown mapped relationship"):
        User.with_("name")
    with pytest.raises(TypeError, match="pgvector column"):
        User.query().nearest("name", [1, 0])


async def test_fastapi_injection_binds_the_native_request_session() -> None:
    """Use the same native session through FastAPI and the database facade.

    Request teardown closes the binding when the handler finishes.
    """
    url = environ["TITANSPAN_SMOKE_POSTGRES"].replace(
        "postgresql:",
        "postgresql+psycopg:",
    )
    async with Application(providers=(DatabaseProvider(url),)) as app:

        @app.asgi.get("/database")
        @inject
        async def database(session: FromDishka[AsyncSession]) -> dict[str, int]:
            """Look up the transaction's native session inside a route.

            Returns:
                A result from the configured PostgreSQL connection.
            """
            async with DB.transaction():
                assert await DB.session() is session
                result = await session.scalar(text("SELECT 1"))
                return {"result": int(result)}

        async with AsyncClient(
            transport=ASGITransport(app=app.asgi),
            base_url="http://test",
        ) as client:
            response = await client.get("/database")
        assert response.status_code == HTTPStatus.OK
        assert response.json() == {"result": 1}
        with pytest.raises(RuntimeError, match="session scope"):
            await DB.session()


async def test_explicit_transaction_commits_after_a_read(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    """Persist writes after SQLAlchemy starts a transaction for a read.

    Check the result after closing the original session.
    """
    async with DB.scope(sessions), DB.transaction():
        user = await User.create(name="Original")
        identity = user.id

    async with DB.scope(sessions):
        user = await User.find(identity)
        assert user is not None
        with pytest.raises(ValueError, match="rollback"):
            await _roll_back()

    async with DB.scope(sessions):
        user = await User.find(identity)
        assert user is not None
        async with DB.transaction():
            with pytest.raises(ValueError, match="rollback"):
                await _roll_back()
            async with DB.transaction():
                user.name = "Updated"
                await user.save()

    async with DB.scope(sessions):
        assert not await User.where("name", "Discard").exists()
        user = await User.find(identity)
        assert user is not None
        assert user.name == "Updated"


async def test_first_limits_the_sql_and_respects_zero(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    """Ask PostgreSQL for one row while retaining offset and zero limits.

    Observe the executed SQL through a native SQLAlchemy event.
    """
    async with DB.scope(sessions), DB.transaction():
        await User.create(name="A")
        await User.create(name="B")
        engine = (await DB.session()).bind
        assert isinstance(engine, AsyncEngine)
        statements: list[str] = []

        @event.listens_for(engine.sync_engine, "before_cursor_execute")
        def record(
            _connection: object,
            _cursor: object,
            statement: str,
            _parameters: object,
            _context: object,
            _executemany: bool,
        ) -> None:
            """Record the SQL emitted by the native engine.

            The test checks that the first selection uses a SQL limit.
            """
            statements.append(statement)

        try:
            user = await User.query().order_by("name").offset(1).first()
            assert user is not None
            assert user.name == "B"
            assert "LIMIT" in statements[-1]
            assert "LIMIT ALL" not in statements[-1]
            assert await User.query().limit(0).first() is None
        finally:
            event.remove(engine.sync_engine, "before_cursor_execute", record)


async def test_nested_application_scopes_resolve_separate_sessions() -> None:
    """Resolve one native session per scope even within one task.

    Leaving the inner scope restores the outer session.
    """
    url = environ["TITANSPAN_SMOKE_POSTGRES"].replace(
        "postgresql:",
        "postgresql+psycopg:",
    )
    app = Application(providers=(DatabaseProvider(url),))
    async with app, app.scope() as scope:
        outer = await DB.session()
        assert outer is await scope.make(AsyncSession)
        async with app.scope() as nested:
            inner = await DB.session()
            assert inner is await nested.make(AsyncSession)
            assert inner is not outer
        assert await DB.session() is outer
