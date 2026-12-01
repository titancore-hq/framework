"""Define a failing resolver fixture for container lifecycle tests.

The fixture records cleanup after a startup failure.
"""

from __future__ import annotations

from typing import Self


class FailingNativeContainer:
    """Record cleanup when native startup raises.

    The fake isolates the adapter's terminal failure path.
    """

    def __init__(self) -> None:
        """Initialise the recorded cleanup state.

        Cleanup receives the original startup exception.
        """
        self.closed_exception: BaseException | None = None

    async def __aenter__(self) -> Self:
        """Raise the startup failure consumed by the facade.

        The failure exercises terminal startup cleanup.
        """
        message = "native startup failed"
        raise RuntimeError(message)

    async def close(self, exception: BaseException | None = None) -> None:
        """Record the exception passed to native cleanup.

        The adapter must preserve this exception object.
        """
        self.closed_exception = exception


__all__ = ["FailingNativeContainer"]
