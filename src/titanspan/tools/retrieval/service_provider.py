"""Bind native vector retrieval to the application database pool.

LangChain and pgvector own document storage and similarity search.
"""

from langchain_core.embeddings import Embeddings
from langchain_postgres import PGEngine, PGVectorStore
from sqlalchemy.ext.asyncio import AsyncEngine

from titanspan.container import Provider, Scope, provide


class RetrievalProvider(Provider):
    """Provide a native vector store for an application-managed table.

    The database component owns the shared SQLAlchemy connection pool.
    """

    def __init__(self, table_name: str) -> None:
        """Record the trusted vector table selected by the application.

        Args:
            table_name: Name of an existing vector table.
        """
        super().__init__()
        self._table_name = table_name

    @provide(scope=Scope.APP)
    async def vector_store(
        self,
        engine: AsyncEngine,
        embeddings: Embeddings,
    ) -> PGVectorStore:
        """Open a vector store over the existing pool and embeddings.

        Args:
            engine: Application SQLAlchemy engine.
            embeddings: Application LangChain embedding model.

        Returns:
            The native PostgreSQL vector store.
        """
        return await PGVectorStore.create(
            PGEngine.from_engine(engine),
            embeddings,
            self._table_name,
        )
