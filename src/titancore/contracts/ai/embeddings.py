"""Describe reusable typed embedding generation.

Applications retain source storage and retrieval authorization policy.
"""

from collections.abc import Sequence
from typing import Protocol


class Embeddings(Protocol):
    """Represent an application-scoped embedding configuration.

    Profiles distinguish vectors generated with incompatible configurations.
    """

    @property
    def profile(self) -> str:
        """Identify the provider, model and dimensions used for indexing.

        Returns:
            A stable embedding configuration identifier.
        """
        ...

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return vectors aligned with the input texts.

        Args:
            texts: Ordered application texts.
        """
        ...


__all__ = ["Embeddings"]
