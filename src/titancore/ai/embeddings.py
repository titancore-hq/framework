"""Validate reusable embeddings over the existing provider adapter.

The native SDK owns transport, tokenization and batching.
"""

import math
from collections.abc import Sequence

from titancore.ai.exceptions import AIError
from titancore.config import Repository
from titancore.contracts.ai import AIManager as AIManagerContract
from titancore.contracts.ai.embeddings import Embeddings as EmbeddingsContract


class Embeddings(EmbeddingsContract):
    """Scope generated vectors to a configured model and dimension.

    This service owns neither a second model client nor vector storage.
    """

    def __init__(self, config: Repository, ai: AIManagerContract) -> None:
        """Retain the canonical configuration and AI lifecycle owner.

        Args:
            config: Application configuration repository.
            ai: Existing model execution service.
        """
        self._ai = ai
        self._dimensions = config.integer("ai.embeddings.dimensions", 1536)
        model = config.string("ai.embeddings.model", "")
        self._profile = f"openai:{model}:{self._dimensions}"

    @property
    def profile(self) -> str:
        """Identify compatible vectors for application index scoping.

        Returns:
            The configured provider, model and dimension identifier.
        """
        return self._profile

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Delegate vector generation and validate the returned batch.

        Args:
            texts: Ordered application texts.

        Returns:
            Finite vectors matching input count and configured dimensions.
        """
        vectors = await self._ai.embed(texts)
        if len(vectors) != len(texts) or any(
            len(vector) != self._dimensions
            or any(not math.isfinite(value) for value in vector)
            for vector in vectors
        ):
            message = "Embedding output does not match the configured batch."
            raise AIError(message)
        return vectors


__all__ = ["Embeddings"]
