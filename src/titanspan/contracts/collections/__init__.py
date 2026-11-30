"""Define generic collection operations without owning data processing.

Concrete collection types retain their eager or lazy evaluation semantics.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Iterator


@runtime_checkable
class Collection[ItemT](Protocol):
    """Describe an iterable collection with typed transformations.

    Implementations may evaluate transformations eagerly or lazily.
    """

    def __iter__(self) -> Iterator[ItemT]:
        """Iterate over the values according to the concrete evaluation mode.

        Returns:
            An iterator over this collection's values.
        """
        ...

    def __len__(self) -> int:
        """Return the number of values when the collection can determine it.

        Returns:
            The collection size.
        """
        ...

    def map[ResultT](
        self,
        callback: Callable[[ItemT], ResultT],
    ) -> Collection[ResultT]:
        """Transform every value with a typed callback.

        Args:
            callback: Function applied once to each value.

        Returns:
            A collection of callback results.
        """
        ...

    def filter(
        self,
        predicate: Callable[[ItemT], bool],
    ) -> Collection[ItemT]:
        """Keep values for which the predicate returns true.

        Args:
            predicate: Test applied to each value.

        Returns:
            A collection containing the matching values.
        """
        ...

    def group_by(
        self,
        key: Callable[[ItemT], Hashable],
    ) -> dict[Hashable, list[ItemT]]:
        """Group values by a hashable key computed from each value.

        Args:
            key: Function that selects a grouping key.

        Returns:
            A mapping from each key to its matching values.
        """
        ...


__all__ = ["Collection"]
