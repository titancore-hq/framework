"""Prepare local environment files without replacing configured secrets.

Secrets remain in the trusted application root and never enter console output.
"""

from secrets import token_urlsafe
from typing import ClassVar

from titancore import Application
from titancore.console import Command


class EnvironmentSetupCommand(Command):
    """Create local configuration and initialize an empty app signing key.

    Existing nonempty keys and environment values remain unchanged.
    """

    signature: ClassVar[str] = "env:setup"
    description: ClassVar[str] = "Prepare local environment configuration."

    def __init__(self, application: Application) -> None:
        """Retain the trusted application root.

        Args:
            application: Canonical application lifecycle owner.
        """
        self._application = application

    def prepare(self, *, rotate: bool = False) -> None:
        """Copy missing configuration and safely initialize the signing key.

        Args:
            rotate: Explicitly replace an existing signing key.
        """
        destination = self._application.environment_file_path
        if not destination.exists():
            template = self._application.path(".env.example")
            destination.touch(mode=0o600, exist_ok=False)
            destination.write_text(template.read_text(encoding="utf-8"))
        lines = destination.read_text(encoding="utf-8").splitlines()
        if not any(line.startswith("APP_KEY=") for line in lines):
            lines.append("APP_KEY=")
        values = [
            f"APP_KEY={token_urlsafe(48)}"
            if line == "APP_KEY=" or (rotate and line.startswith("APP_KEY="))
            else line
            for line in lines
        ]
        destination.write_text("\n".join(values) + "\n", encoding="utf-8")

    def handle(self) -> int:
        """Initialize missing local configuration values.

        Returns:
            Successful process exit status.
        """
        self.prepare()
        return 0


__all__ = ["EnvironmentSetupCommand"]
