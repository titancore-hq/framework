"""Declare paired schema operations inside native Alembic revisions.

Applications expose bound up and down methods as upgrade and downgrade.
"""

from abc import ABC, abstractmethod


class Migration(ABC):
    """Group reversible application schema changes in one class.

    Alembic retains revision identity, graph and transaction ownership.
    """

    @abstractmethod
    def up(self) -> None:
        """Apply the application's schema change.

        The active native revision owns the transaction.
        """
        ...

    @abstractmethod
    def down(self) -> None:
        """Reverse the application's schema change.

        The active native revision owns the transaction.
        """
        ...


__all__ = ["Migration"]
