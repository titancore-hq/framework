"""Compose small typed operations over native iterables.

Python and more-itertools own the collection algorithms.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping
from operator import itemgetter
from typing import TYPE_CHECKING, Any, cast

from more_itertools import unique_everseen

if TYPE_CHECKING:
    from _typeshed import SupportsRichComparison

type _ComparableItems = list[SupportsRichComparison]


class Collection[T]:
    """Represent an eager sequence with typed transformation methods.

    Each transformation returns a new collection.
    """

    def __init__(self, items: Iterable[T]) -> None:
        """Materialize an iterable.

        The collection owns its list of values.
        """
        self._items = list(items)

    def all(self) -> list[T]:
        """Return a list of the values.

        The caller owns the returned copy.
        """
        return self._items.copy()

    def map[U](self, transform: Callable[[T], U]) -> Collection[U]:
        """Transform each value.

        Preserve the result type of the callable.
        """
        return Collection(map(transform, self._items))

    def filter(self, predicate: Callable[[T], bool]) -> Collection[T]:
        """Keep values that satisfy a predicate.

        Retain the original order.
        """
        return Collection(filter(predicate, self._items))

    def reject(self, predicate: Callable[[T], bool]) -> Collection[T]:
        """Drop values that satisfy a predicate.

        Retain the original order.
        """
        return self.filter(lambda item: not predicate(item))

    def first(self) -> T | None:
        """Return the first value.

        An empty collection returns None.
        """
        return next(iter(self._items), None)

    def count(self) -> int:
        """Return the number of collected values.

        Duplicate values are included.
        """
        return len(self._items)

    def pluck(
        self: Collection[Mapping[str, Any]], key: str
    ) -> Collection[object]:
        """Extract one mapping key from each value.

        Missing keys raise the native KeyError.
        """
        return self.map(itemgetter(key))

    def unique(self) -> Collection[T]:
        """Keep the first occurrence of each value.

        The native helper preserves encounter order.
        """
        return Collection(unique_everseen(self._items))

    def sort(self, *, key: Callable[[T], Any] | None = None) -> Collection[T]:
        """Sort comparable values or their selected keys.

        Use Python's stable sort.
        """
        if key is None:
            # The native sort rejects values that have no ordering.
            comparable = cast("_ComparableItems", self._items)
            items = cast("list[T]", sorted(comparable))
        else:
            items = sorted(self._items, key=key)
        return Collection(items)

    def group_by[K: Hashable](
        self,
        key: Callable[[T], K],
    ) -> dict[K, list[T]]:
        """Group values by a hashable key.

        Preserve encounter order within each group.
        """
        groups: defaultdict[K, list[T]] = defaultdict(list)
        for item in self._items:
            groups[key(item)].append(item)
        return dict(groups)


def collect[T](items: Iterable[T]) -> Collection[T]:
    """Create a typed collection from an iterable.

    Its transformations are eager.
    """
    return Collection(items)
