"""Run console declarations with native parsing and the application lifecycle.

The console kernel is separate from HTTP and uses the canonical container.
"""

import asyncio
import shlex
import sys
from argparse import ArgumentParser, Namespace
from collections.abc import Callable, Sequence
from runpy import run_path
from typing import Self, cast

from titancore import Application
from titancore.console import Command
from titancore.console.commands import (
    EnvironmentSetupCommand,
    KeyGenerateCommand,
    MigrateCommand,
    MigrateRollbackCommand,
    MigrateStatusCommand,
    SeedCommand,
)
from titancore.console.commands.queue_work import QueueWorkCommand
from titancore.console.signature import configure_signature
from titancore.container import Provider, Scope
from titancore.contracts.console import Kernel as KernelContract
from titancore.contracts.foundation import ExceptionHandler
from titancore.database import Database
from titancore.facades.titan import Titan
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import QueueManager
from titancore.support.callbacks import resolve_awaitable


class Kernel(KernelContract):
    """Compose native parsing with existing application services.

    Command classes use constructor injection and own their option declarations.
    """

    def __init__(self, application: Application) -> None:
        """Register available framework commands and discover console routes.

        Args:
            application: Composed application whose lifecycle this kernel owns.
        """
        if not application.has_been_bootstrapped():
            application.bootstrap_with(default_bootstrappers())
        self._application = application
        self._parser = ArgumentParser(prog="titan")
        self._commands = self._parser.add_subparsers(
            dest="_console_command", required=True
        )
        self.commands(EnvironmentSetupCommand, KeyGenerateCommand)
        if application.bound(Database):
            self.commands(
                MigrateCommand,
                MigrateRollbackCommand,
                MigrateStatusCommand,
                SeedCommand,
            )
        if application.bound(QueueManager):
            self.commands(QueueWorkCommand)
        configured = application.commands_path
        source = (
            configured
            if configured is not None
            else application.path("routes/console.py")
        )
        if source.is_file():
            with Titan.using(self):
                run_path(str(source))

    def commands(self, *commands: type[Command]) -> Self:
        """Register command classes through the canonical service provider.

        Args:
            commands: Application or framework command declarations.

        Returns:
            This kernel for fluent composition.
        """
        provider = Provider()
        for command in commands:
            parser = self._commands.add_parser(
                command.signature.split()[0], help=command.description
            )
            command.configure(parser)
            parser.set_defaults(_console_action=command)
            provider.provide_service(command, scope=Scope.APP)
        self._application.register(provider)
        return self

    def command(self, name: str, callback: Callable[..., object]) -> None:
        """Declare a callback in the existing native parser.

        Args:
            name: Colon-separated command name.
            callback: Container-invoked application callback.
        """
        parser = self._commands.add_parser(name.split()[0])
        configure_signature(parser, name)
        parser.set_defaults(_console_action=callback)

    def _parse(self, arguments: str | Sequence[str] | None) -> Namespace:
        """Parse quoted command text or a list of native arguments.

        Args:
            arguments: Command text, argument tokens or process defaults.

        Returns:
            Native parsed command and arguments.
        """
        if isinstance(arguments, str):
            try:
                arguments = shlex.split(arguments)
            except ValueError as error:
                self._parser.error(str(error))
        return self._parser.parse_args(arguments)

    async def call(self, arguments: str | Sequence[str] | None = None) -> int:
        """Execute within a borrowed active application lifecycle.

        Args:
            arguments: Command text or arguments without the executable name.

        Returns:
            Command, usage or safe failure exit status.
        """
        application = self._application
        if not application.is_booted():
            message = "Programmatic commands require an active application."
            raise RuntimeError(message)
        try:
            parsed = self._parse(arguments)
        except SystemExit as error:
            return int(error.code or 0)
        handler = cast("ExceptionHandler", application.make(ExceptionHandler))
        try:
            with Titan.using(self):
                action: object = vars(parsed)["_console_action"]
                if isinstance(action, type) and issubclass(action, Command):
                    command = await application.get(action)
                    with command.using_input(parsed):
                        result = await resolve_awaitable(command.handle())
                else:
                    result = await resolve_awaitable(
                        application.call(
                            cast("Callable[..., object]", action),
                            {
                                key: value
                                for key, value in vars(parsed).items()
                                if key
                                not in {"_console_action", "_console_command"}
                            },
                        )
                    )
            return int(result) if isinstance(result, int) else 0
        except Exception as error:
            handler.report(error)
            sys.stderr.write(handler.render_for_console(error) + "\n")
            return 1

    async def run(self, arguments: str | Sequence[str] | None = None) -> int:
        """Run a standalone invocation or borrow an already active app.

        Args:
            arguments: Command text or arguments without the executable name.

        Returns:
            Native parser, command, or safe error exit status.
        """
        application = self._application
        if application.is_booted():
            return await self.call(arguments)
        try:
            self._parse(arguments)
        except SystemExit as error:
            await application.shutdown()
            return int(error.code or 0)
        handler = cast("ExceptionHandler", application.make(ExceptionHandler))
        try:
            async with application:
                return await self.call(arguments)
        except Exception as error:
            sys.stderr.write(handler.render_for_console(error) + "\n")
            return 1

    def handle(self, arguments: str | Sequence[str] | None = None) -> int:
        """Run a standalone CLI entry point through native asyncio.

        Args:
            arguments: Command text or arguments without the executable name.

        Returns:
            The selected command's exit status.
        """
        try:
            return asyncio.run(self.run(arguments))
        except KeyboardInterrupt:
            return 130


__all__ = ["Kernel"]
