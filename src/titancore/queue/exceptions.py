"""Define safe queue failures without payload or credential disclosure.

Native transport errors retain their original exception categories.
"""


class JobFailedError(RuntimeError):
    """Report terminal execution failure through a safe message.

    Detailed application failures belong in controlled application telemetry.
    """

    def __init__(self) -> None:
        """Create a diagnostic without exception or payload contents.

        Workers may persist this safe failure category.
        """
        super().__init__("Queue job failed.")


__all__ = ["JobFailedError"]
