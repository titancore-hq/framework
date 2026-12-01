"""Define the public database unit-of-work contract.

The contract keeps database facades independent from ORM implementation code.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class DatabaseSession(Protocol):
    """Represent one framework-owned database unit of work.

    Concrete sessions may expose the framework's fluent model API.
    """

    async def flush(self) -> None:
        """Flush pending changes without committing the transaction.

        The owning database context retains commit responsibility.
        """
        ...


__all__ = ["DatabaseSession"]
