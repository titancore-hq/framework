"""Execute the application's configured seeder through the container.

The framework owns orchestration while seed data stays in application code.
"""

from typing import ClassVar

from titancore.config import Repository
from titancore.console import Command
from titancore.contracts.container import Container as ContainerContract
from titancore.database.seeder import Seeder


class SeedCommand(Command):
    """Run the configured root application seeder.

    Seeders use the existing container and transaction boundaries.
    """

    signature: ClassVar[str] = "db:seed"
    description: ClassVar[str] = "Run the configured application seeder."

    def __init__(
        self, config: Repository, container: ContainerContract
    ) -> None:
        """Retain canonical configuration and service resolution.

        Args:
            config: Bootstrapped application configuration.
            container: Application-owned dependency resolver.
        """
        self._config = config
        self._container = container

    async def handle(self) -> int:
        """Resolve the configured application-owned root seeder.

        Returns:
            Successful process exit status.
        """
        seeder = self._config.get("database.seeder")
        if not isinstance(seeder, type) or not issubclass(seeder, Seeder):
            message = (
                "Configure database.seeder with a registered Seeder class."
            )
            raise TypeError(message)
        await (await self._container.get(seeder)).run()
        return 0


__all__ = ["SeedCommand"]
