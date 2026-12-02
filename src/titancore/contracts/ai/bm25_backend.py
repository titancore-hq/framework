"""Describe the native lexical ranking boundary.

The upstream library returns one score per indexed source item.
"""

from collections.abc import Sequence
from typing import Protocol


class BM25Backend(Protocol):
    """Keep the untyped dependency boundary narrow.

    Application source types never enter the native ranker.
    """

    def get_scores(self, query: Sequence[str]) -> Sequence[float]:
        """Score an already tokenized query against the native corpus.

        Args:
            query: Normalized query tokens.
        """
        ...


__all__ = ["BM25Backend"]
