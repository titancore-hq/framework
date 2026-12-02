"""Define the hello-world controller action.

The framework resolves constructor services in the active request scope.
"""

from greeting_service import GreetingService


class WelcomeController:
    """Return a greeting through an injected application service.

    Routing names the controller class and its action explicitly.
    """

    def __init__(self, service: GreetingService) -> None:
        """Retain the constructor-injected greeting service.

        Args:
            service: Application-owned greeting service.
        """
        self._service = service

    def show(self) -> dict[str, str]:
        """Return the configured greeting.

        Returns:
            The public welcome response.
        """
        return {"message": self._service.message()}


__all__ = ["WelcomeController"]
