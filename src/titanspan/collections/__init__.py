"""Expose typed collection conveniences.

The implementation delegates to Python and more-itertools.
"""

from titanspan.collections.collection import Collection, collect

__all__ = ["Collection", "collect"]
