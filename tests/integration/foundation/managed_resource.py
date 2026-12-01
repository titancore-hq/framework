"""Provide the integration resource lifecycle fixture type.

The fixture keeps resource ownership observable in integration tests.
"""


class ManagedResource:
    """Represent a dependency whose lifetime the resolver owns.

    Its final state demonstrates container-managed cleanup.
    """

    def __init__(self) -> None:
        """Start the resource in an open state.

        The provider changes ``closed`` during native finalization.
        """
        self.closed = False


__all__ = ["ManagedResource"]
