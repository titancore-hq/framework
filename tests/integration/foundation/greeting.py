"""Define the greeting service used by ASGI composition tests.

The service keeps provider tests focused on application-scoped resolution.
"""


class Greeting:
    """Represent one application-scoped greeting service.

    Its value comes from the configuration repository used at bootstrap.
    """

    def __init__(self, name: str) -> None:
        """Store the configured application name.

        Args:
            name: Application name used in the response.
        """
        self.name = name


__all__ = ["Greeting"]
