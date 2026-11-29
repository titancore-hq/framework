"""Register native PostgreSQL memory in the application container.

LangGraph owns memory records and the connection pool.
"""

from collections.abc import AsyncIterator

from langgraph.store.postgres.aio import AsyncPostgresStore
from pydantic import PostgresDsn

from titanspan.container import Provider, Scope, provide


class MemoryProvider(Provider):
    """Provide the native LangGraph store in application scope.

    The application installs the store schema with its database setup.
    """

    def __init__(self, memory_url: PostgresDsn) -> None:
        """Record the validated PostgreSQL URL for memory.

        Args:
            memory_url: PostgreSQL connection URL understood by Psycopg.
        """
        super().__init__()
        self._memory_url = str(memory_url)

    @provide(scope=Scope.APP)
    async def memory_store(self) -> AsyncIterator[AsyncPostgresStore]:
        """Open the store and close it with the application.

        Yields:
            The native asynchronous LangGraph PostgreSQL store.
        """
        async with AsyncPostgresStore.from_conn_string(
            self._memory_url,
            pool_config={},
        ) as store:
            yield store
