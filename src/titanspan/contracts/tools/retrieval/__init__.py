"""Define configured retrieval boundaries over native document libraries.

Document access remains subject to application authorization policies.
"""

from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class Document(Protocol):
    """Describe document content and application-owned metadata.

    Native document libraries may provide additional fields and methods.
    """

    @property
    def page_content(self) -> str:
        """Return the text selected for retrieval and model context.

        Returns:
            The document text.
        """
        ...

    @property
    def metadata(self) -> Mapping[str, object]:
        """Return metadata used by the authorized retrieval layer.

        Returns:
            The document's application-defined metadata.
        """
        ...


@runtime_checkable
class Retriever[DocumentT](Protocol):
    """Describe asynchronous retrieval over a configured vector store.

    Embedding and PostgreSQL query execution remain native dependency work.
    """

    async def retrieve(
        self,
        query: str,
        *,
        limit: int | None = None,
    ) -> Sequence[DocumentT]:
        """Return authorized documents relevant to a search query.

        Args:
            query: Text embedded by the configured provider.
            limit: Optional maximum number of results.

        Returns:
            Documents in native retriever order.
        """
        ...


__all__ = ["Document", "Retriever"]
