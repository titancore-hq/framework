"""Define errors raised by the application container.

The exception remains independent of foundation composition.
"""


class ApplicationLifecycleError(RuntimeError):
    """Report invalid container startup, shutdown, or service access.

    Callers can catch this error when managing lifecycle transitions.
    """


class ServiceRegistrationError(ValueError):
    """Report a registration that could not produce a valid service graph.

    The previous container registrations remain available.
    """


class ServiceResolutionError(LookupError):
    """Report a service unavailable through the public container API.

    The original resolver error is retained as the exception cause.
    """


class ServiceCleanupError(RuntimeError):
    """Report delegated resource cleanup failure.

    The exception cause retains the failed resource details.
    """


__all__ = [
    "ApplicationLifecycleError",
    "ServiceCleanupError",
    "ServiceRegistrationError",
    "ServiceResolutionError",
]
