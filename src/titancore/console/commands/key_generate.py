"""Generate an application key through the shared environment command.

Explicit invocation rotates the local key for the next application reload.
"""

from typing import ClassVar

from titancore.console.commands.environment_setup import EnvironmentSetupCommand


class KeyGenerateCommand(EnvironmentSetupCommand):
    """Rotate only the application signing key.

    Other configured environment values remain unchanged.
    """

    signature: ClassVar[str] = "key:generate"
    description: ClassVar[str] = "Generate a new app signing key."

    def handle(self) -> int:
        """Rotate the key at the operator's explicit request.

        Returns:
            Successful process exit status.
        """
        self.prepare(rotate=True)
        return 0


__all__ = ["KeyGenerateCommand"]
