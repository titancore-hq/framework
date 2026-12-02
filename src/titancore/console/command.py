"""Declare console commands over native argument parsing.

Applications provide behavior; the kernel owns dependency and app lifecycle.
"""

import sys
from abc import ABC, abstractmethod
from argparse import ArgumentParser, Namespace
from collections.abc import Awaitable, Generator
from contextlib import contextmanager
from contextvars import ContextVar
from getpass import getpass
from typing import ClassVar

from titancore.console.signature import configure_signature


class Command(ABC):
    """Define an injectable console command.

    Names use colon-separated module actions; argparse owns option syntax.
    """

    _input: ClassVar[ContextVar[Namespace | None]] = ContextVar(
        "titancore_command_input", default=None
    )

    signature: ClassVar[str]
    description: ClassVar[str] = ""

    @classmethod
    def configure(cls, _parser: ArgumentParser) -> None:
        """Declare optional command arguments using native parsing.

        Args:
            _parser: Native parser owned by this command's kernel.
        """
        configure_signature(_parser, cls.signature)

    def set_input(self, arguments: Namespace) -> None:
        """Retain native parsed input for the command invocation.

        Args:
            arguments: Native parser result supplied by the kernel.
        """
        self._input.set(arguments)

    @contextmanager
    def using_input(self, arguments: Namespace) -> Generator[None]:
        """Scope input to one nested or concurrent invocation.

        Args:
            arguments: Native parser result for this call.

        Yields:
            Control with isolated command input.
        """
        token = self._input.set(arguments)
        try:
            yield
        finally:
            self._input.reset(token)

    def argument(self, name: str) -> object:
        """Read one named positional value.

        Args:
            name: Declared argument name.

        Returns:
            The native parsed value.
        """
        values = self._input.get()
        if values is None:
            message = "Command input is unavailable outside invocation."
            raise RuntimeError(message)
        return getattr(values, name.replace("-", "_"))

    def option(self, name: str) -> object:
        """Read one named option value.

        Args:
            name: Declared option name.

        Returns:
            The native parsed value.
        """
        return self.argument(name)

    @staticmethod
    def secret(prompt: str) -> str:
        """Read a secret using the native terminal's hidden input.

        Args:
            prompt: User-facing input prompt.

        Returns:
            Secret entered by the operator.
        """
        return getpass(prompt)

    @staticmethod
    def info(message: str) -> None:
        """Write one normal console message.

        Args:
            message: Safe user-facing output.
        """
        sys.stdout.write(message + "\n")

    @abstractmethod
    def handle(self) -> int | None | Awaitable[int | None]:
        """Execute a parsed command with injected constructor services.

        Returns:
            An exit status, or None for success.
        """
        ...


__all__ = ["Command"]
