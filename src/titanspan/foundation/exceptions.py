"""Define errors raised by the application lifecycle.

These errors describe misuse of application startup and shutdown.
"""


class ApplicationLifecycleError(RuntimeError):
    """Report an invalid application startup or service access operation.

    Callers can catch this type when managing lifecycle transitions.
    """


__all__ = ["ApplicationLifecycleError"]
