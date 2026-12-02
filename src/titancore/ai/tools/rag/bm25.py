"""Adapt established lexical ranking to application source objects.

The dependency owns index statistics and scoring; applications own filtering.
"""

import re
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, cast

# The upstream package is untyped; narrow its constructor at this boundary.
from rank_bm25 import (  # pyright: ignore[reportMissingTypeStubs]
    BM25Plus,  # pyright: ignore[reportUnknownVariableType]
)

if TYPE_CHECKING:
    from titancore.contracts.ai.bm25_backend import BM25Backend


class BM25[ItemT]:
    """Rank caller-supplied items without assuming their source schema.

    Inputs must already satisfy application authorization and source filters.
    """

    def __init__(
        self,
        items: Sequence[ItemT],
        *,
        text: Callable[[ItemT], str],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        """Build the native index from an explicit application projection.

        Args:
            items: Ordered authorized candidate objects.
            text: Application text projection for each object.
            k1: Positive saturation parameter.
            b: Length normalization between zero and one.
        """
        if k1 <= 0 or not 0 <= b <= 1:
            message = "BM25 parameters are outside their valid range."
            raise ValueError(message)
        self._items = tuple(items)
        corpus = [self._tokens(text(item)) for item in self._items]
        factory = cast("Callable[..., BM25Backend]", BM25Plus)
        # A zero baseline avoids ranking sources that contain no query terms.
        self._backend = (
            factory(corpus, k1=k1, b=b, delta=0) if any(corpus) else None
        )

    @staticmethod
    def _tokens(text: str) -> list[str]:
        """Normalize default lexical tokens before delegating scoring.

        Args:
            text: Explicit application source or query text.

        Returns:
            Lowercase alphanumeric tokens.
        """
        return re.findall(r"[a-z0-9]+", text.casefold())

    def search(
        self, query: str, *, limit: int = 5
    ) -> list[tuple[ItemT, float]]:
        """Return positive lexical matches from the native scoring result.

        Args:
            query: Untrusted query text treated only as token data.
            limit: Maximum retained candidate count.

        Returns:
            Original source objects and their native lexical scores.
        """
        if self._backend is None or limit < 1:
            return []
        tokens = self._tokens(query)
        if not tokens:
            return []
        ranked = [
            (index, float(score))
            for index, score in enumerate(self._backend.get_scores(tokens))
            if score > 0
        ]
        ranked.sort(key=lambda pair: pair[1], reverse=True)
        return [(self._items[index], score) for index, score in ranked[:limit]]


__all__ = ["BM25"]
