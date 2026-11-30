"""Define namespace-scoped contracts for persistent AI memory.

Implementations must preserve application authorization and durable storage.
"""

from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable

from titanspan.contracts.http.types import JsonValue


@runtime_checkable
class MemorySearchResult(Protocol):
    """Describe one native persistent-memory search match.

    Scores may be absent when the backing store does not rank a result.
    """

    @property
    def key(self) -> str:
        """Return the record key in the trusted namespace.

        Returns:
            The stable key associated with the stored value.
        """
        ...

    @property
    def value(self) -> Mapping[str, JsonValue]:
        """Return the stored structured JSON value.

        Returns:
            The application-defined memory record.
        """
        ...

    @property
    def score(self) -> float | None:
        """Return a native semantic score when one is available.

        Returns:
            The backend score or ``None`` when no score is provided.
        """
        ...


@runtime_checkable
class MemoryNamespace(Protocol):
    """Describe operations within one authorized memory namespace.

    The namespace owner must enforce identity boundaries before searching.
    """

    async def put(self, key: str, value: Mapping[str, JsonValue]) -> None:
        """Persist one structured value under this namespace.

        Args:
            key: Stable memory record key.
            value: JSON-compatible data owned by the application.
        """
        ...

    async def get(self, key: str) -> Mapping[str, JsonValue] | None:
        """Read one memory value from this namespace.

        Args:
            key: Stable memory record key.

        Returns:
            The stored value, or ``None`` when no record exists.
        """
        ...

    async def search(
        self,
        query: str,
        *,
        limit: int = 10,
    ) -> Sequence[MemorySearchResult]:
        """Search this namespace through configured semantic embeddings.

        Args:
            query: Search text embedded by the configured provider.
            limit: Maximum number of native matches to return.

        Returns:
            Matching records in native store order.
        """
        ...

    async def delete(self, key: str) -> None:
        """Delete one record from this authorized namespace.

        Args:
            key: Stable memory record key.
        """
        ...


@runtime_checkable
class PersistentMemory(Protocol):
    """Describe application-scoped access to persistent memory namespaces.

    PostgreSQL remains the persistent source of truth for these records.
    """

    async def namespace(
        self,
        name: str,
        identity: str,
    ) -> MemoryNamespace:
        """Open one trusted namespace for an authenticated identity.

        Args:
            name: Application-defined namespace name.
            identity: Authenticated owner identifier.

        Returns:
            A scoped namespace facade.
        """
        ...


__all__ = ["MemoryNamespace", "MemorySearchResult", "PersistentMemory"]
