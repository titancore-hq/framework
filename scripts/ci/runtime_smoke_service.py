"""Define the service used by the installed-package smoke check.

The service verifies configuration-backed request injection.
"""


class SmokeService:
    """Return a value assembled from installed application configuration.

    The service is resolved during a real HTTP request.
    """

    def __init__(self, application_name: str) -> None:
        """Retain the application name for the response.

        Args:
            application_name: Name resolved from application configuration.
        """
        self.application_name = application_name


__all__ = ["SmokeService"]
