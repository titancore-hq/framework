"""Expose persistent memory operations in an explicit trusted namespace.

LangGraph owns PostgreSQL storage, embeddings, and semantic search.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langgraph.store.base import SearchItem
    from langgraph.store.postgres.aio import AsyncPostgresStore


class Memory:
    """Select a trusted namespace on the configured native store.

    Resolve this facade from Dishka and use application-owned identities.
    """

    def __init__(self, store: AsyncPostgresStore) -> None:
        """Retain the application-scoped native memory store.

        Args:
            store: Resource managed by the application memory provider.
        """
        self.store = store

    def namespace(self, kind: str, identity: str) -> MemoryNamespace:
        """Scope memory operations to a trusted application identity.

        Args:
            kind: Application-defined category such as users or agents.
            identity: Trusted user, agent, or workflow identifier.

        Returns:
            A facade for the selected namespace.

        Raises:
            ValueError: If a namespace segment is empty.
        """
        if not kind or not identity:
            message = "Both memory namespace segments must be nonempty."
            raise ValueError(message)
        return MemoryNamespace(self.store, (kind, identity))


class MemoryNamespace:
    """Perform operations within one selected memory namespace.

    The namespace comes from the trusted application, not request data.
    """

    def __init__(
        self,
        store: AsyncPostgresStore,
        namespace: tuple[str, str],
    ) -> None:
        """Bind the native store to a namespace for facade operations.

        Args:
            store: Application-scoped native memory store.
            namespace: Fixed application identity namespace.
        """
        self._store = store
        self._namespace = namespace

    async def put(self, key: str, value: dict[str, object]) -> None:
        """Write a record in this namespace.

        Args:
            key: Record identifier.
            value: JSON-compatible record to persist.
        """
        await self._store.aput(self._namespace, key, value)

    async def get(self, key: str) -> dict[str, object] | None:
        """Read a record in this namespace.

        Args:
            key: Record identifier.

        Returns:
            The stored value or None.
        """
        item = await self._store.aget(self._namespace, key)
        return None if item is None else item.value

    async def delete(self, key: str) -> None:
        """Delete a record in this namespace.

        Args:
            key: Record identifier.
        """
        await self._store.adelete(self._namespace, key)

    async def search(self, query: str, *, limit: int = 10) -> list[SearchItem]:
        """Search this namespace with the configured native index.

        Args:
            query: Text to embed and compare with the stored records.
            limit: Maximum number of results.

        Returns:
            Native LangGraph search results.

        Raises:
            RuntimeError: If the native store has no semantic index.
        """
        if not self._store.index_config:
            message = "Configure a semantic index before searching memory."
            raise RuntimeError(message)
        return await self._store.asearch(
            self._namespace,
            query=query,
            limit=limit,
        )
