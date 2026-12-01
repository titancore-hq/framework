"""Define the greeting service used by the hello-world example.

The service contains only application-facing response behavior.
"""


class GreetingService:
    """Provide the greeting service used by the example route.

    The service has no infrastructure beyond its response text.
    """

    def message(self) -> str:
        """Provide the application welcome text.

        Returns:
            A short welcome message.
        """
        return "Hello, Titanspan"


__all__ = ["GreetingService"]
