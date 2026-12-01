"""Define the common repository contract.

Concrete repositories own their operation semantics. This marker keeps those
contracts grouped without imposing synchronous configuration methods on
asynchronous infrastructure repositories.
"""

from __future__ import annotations

from typing import Protocol


class Repository(Protocol):
    """Mark a repository owned by the framework.

    This boundary is documented in the owning module.
    """


__all__ = ["Repository"]
