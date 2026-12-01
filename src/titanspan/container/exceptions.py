"""Define errors raised by the application container.

The exception remains independent of foundation composition.
"""


class ApplicationLifecycleError(RuntimeError):
    """Report invalid container startup, shutdown, or service access.

    Callers can catch this error when managing lifecycle transitions.
    """


__all__ = ["ApplicationLifecycleError"]
