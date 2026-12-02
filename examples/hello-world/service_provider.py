"""Define the provider used by the hello-world example.

The provider is the example's application composition boundary.
"""

from greeting_service import GreetingService

from titancore.container import Provider, Scope, provide


class ExampleServiceProvider(Provider):
    """Register the greeting service with the application resolver.

    The provider creates one application-scoped greeting service.
    """

    @provide(scope=Scope.APP)
    def provide_greeting(self) -> GreetingService:
        """Construct the application-scoped greeting service.

        Returns:
            The service injected into the welcome route.
        """
        return GreetingService()


__all__ = ["ExampleServiceProvider"]


__all__ = ["ExampleServiceProvider"]
