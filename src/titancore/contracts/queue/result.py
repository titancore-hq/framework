"""Describe application-facing durable job results.

The receipt exposes no native task or serializer.
"""

from typing import Protocol


class Result(Protocol):
    """Inspect a finite-lived result using its native identifier.

    Result expiration is independent of execution completion.
    """

    @property
    def id(self) -> str:
        """Read the opaque job identifier.

        The identifier is not an authorization credential.
        """
        ...

    async def wait(self, seconds: float = 30) -> object:
        """Wait for completion or propagate timeout or safe failure.

        Args:
            seconds: Maximum wait in seconds.
        """
        ...


__all__ = ["Result"]
