"""Register native PostgreSQL memory in the application container.

LangGraph owns memory records and the connection pool.
"""

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from langgraph.store.postgres.aio import AsyncPostgresStore
from pydantic import PostgresDsn

from titanspan.container import Provider, Scope, provide
from titanspan.database.connection import postgres_dsn
from titanspan.facades import Memory

if TYPE_CHECKING:
    from langgraph.store.postgres.base import PostgresIndexConfig


class MemoryProvider(Provider):
    """Provide the native LangGraph store in application scope.

    The application installs the store schema with its database setup.
    """

    def __init__(
        self,
        memory_url: PostgresDsn | str,
        *,
        index: "PostgresIndexConfig | None" = None,
    ) -> None:
        """Record the validated PostgreSQL URL for memory.

        Args:
            memory_url: Native or SQLAlchemy PostgreSQL connection URL.
            index: Native LangGraph semantic index configuration.
        """
        super().__init__()
        self._memory_url = postgres_dsn(str(memory_url))
        self._index = index

    @provide(scope=Scope.APP)
    async def memory_store(self) -> AsyncIterator[AsyncPostgresStore]:
        """Open the store and close it with the application.

        Yields:
            The native asynchronous LangGraph PostgreSQL store.
        """
        async with AsyncPostgresStore.from_conn_string(
            self._memory_url,
            pool_config={},
            index=self._index,
        ) as store:
            yield store

    @provide(scope=Scope.APP)
    def memory_facade(self, store: AsyncPostgresStore) -> Memory:
        """Expose the store's scoped memory facade.

        Args:
            store: Application-managed LangGraph storage resource.

        Returns:
            A facade that can select explicit identity namespaces.
        """
        return Memory(store)
