"""Track random string overrides for one execution context.

Immutable state keeps sequence iteration independent across tasks.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True, slots=True)
class RandomStringState:
    """Store random-string overrides for one execution context.

    Attributes:
        factory: Optional callback used instead of secure random generation.
        sequence: Optional immutable values consumed before the fallback.
        index: Index of the next sequence value in this context.
        when_missing: Optional callback used after sequence exhaustion.

    Notes:
        The immutable state is replaced on sequence consumption so copied
        context variables do not share a mutable counter between tasks.
    """

    factory: Callable[[int], str] | None = None
    sequence: tuple[str, ...] | None = None
    index: int = 0
    when_missing: Callable[[int], str] | None = None


RANDOM_STRING_STATE: ContextVar[RandomStringState | None] = ContextVar(
    "titanspan_support_random_string_state",
    default=None,
)


__all__ = ["RANDOM_STRING_STATE", "RandomStringState"]
