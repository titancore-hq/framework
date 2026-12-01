"""Define the provider used by ASGI composition tests.

The provider exercises configuration-backed application services.
"""

from tests.integration.foundation.greeting import Greeting

from titanspan.config import Repository as ConfigRepository
from titanspan.dependencies import Provider, Scope, provide


class ExampleProvider(Provider):
    """Provide the greeting service through the application resolver.

    This exercises the dependency engine through a real provider.
    """

    @provide(scope=Scope.APP)
    def greeting(self, config: ConfigRepository) -> Greeting:
        """Build the greeting from the registered config repository.

        Args:
            config: Application configuration resolved by the resolver.

        Returns:
            The application-scoped greeting service.
        """
        return Greeting(config.string("app.name"))


__all__ = ["ExampleProvider"]
