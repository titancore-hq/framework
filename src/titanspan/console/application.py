"""Register commands and execute them through the native application.

The private parser handles command-line syntax. Foundation owns service
composition, dependency resolution, startup, and shutdown.
"""

from __future__ import annotations

import signal
import sys
from contextlib import AsyncExitStack
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import partial
from hashlib import sha256
from importlib.machinery import ModuleSpec
from importlib.metadata import entry_points
from importlib.util import module_from_spec, spec_from_file_location
from inspect import (
    Parameter,
    Signature,
    isawaitable,
    isclass,
    iscoroutinefunction,
    isroutine,
    signature,
)
from math import isfinite
from pathlib import Path
from threading import RLock, current_thread, main_thread
from traceback import format_exception
from types import ModuleType
from typing import (
    TYPE_CHECKING,
    Annotated,
    TypeGuard,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

import anyio

from titanspan._application_context import active_application_context
from titanspan.cache import CacheLockTimeoutError, CacheManager
from titanspan.console._backends.typer import TyperBridge
from titanspan.console.events import (
    CommandFinished,
    CommandStarting,
    ConsoleStarting,
)
from titanspan.console.exceptions import (
    CommandDiscoveryError,
    CommandInvocationError,
    CommandRegistrationError,
    ConsoleExitError,
    ConsoleRuntimeError,
)
from titanspan.console.output import SilentConsoleOutput, TerminalOutput
from titanspan.console.parameters import Argument, Option
from titanspan.console.results import ConsoleResult
from titanspan.console.service_provider import ConsoleServiceProvider
from titanspan.contracts.console import ConsoleOutput
from titanspan.contracts.events import EventDispatcher
from titanspan.foundation import Application

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence
    from types import ModuleType

    from titanspan.contracts.console import (
        CommandHandler,
        ConsoleCommand,
    )
    from titanspan.contracts.foundation import ServiceProvider

_COMMAND_ENTRY_POINT_GROUP = "titanspan.commands"
_APPLICATION_RUNTIME_ERROR = (
    "Console execution cannot start inside an active async runtime. "
    "Invoke the command from the process entry point."
)
_INVALID_ACTIVE_APPLICATION_ERROR = (
    "Console execution found an invalid active application context."
)
_INVALID_COMMAND_VALUES_ERROR = (
    "Programmatic command values must match registered CLI parameters."
)
_UNKNOWN_COMMAND_ERROR = "The requested command is not registered."
_NESTED_SYNC_RUNTIME_ERROR = (
    "Synchronous nested execution requires a Console command handler."
)
_INTERRUPTED_EXIT_CODE = 130
_SIGNAL_EXIT_OFFSET = 128
_DEFAULT_ISOLATION_TTL = 3600.0
_DEFAULT_ISOLATION_EXIT_CODE = 0
_MAX_PROCESS_EXIT_CODE = 255
_MAX_ISOLATION_KEY_LENGTH = 1024
_ISOLATED_PARAMETER_NAME = "_titanspan_isolated"
_ISOLATION_EXIT_CODE_PARAMETER_NAME = "_titanspan_isolation_exit_code"
_ISOLATION_KEY_ERROR = "Command isolation keys must be non-empty strings."
_ISOLATION_PARAMETERS_ERROR = (
    "Isolated commands cannot use reserved Console parameter names."
)
_ISOLATION_REQUIRED_ERROR = (
    "Command isolation requires an application-aware command."
)
_INVALID_ISOLATION_EXIT_CODE_ERROR = (
    "Isolation exit codes must be integers from 0 through 255."
)
_ISOLATION_DISABLED_ERROR = "This command is not registered as isolatable."
_ISOLATION_OPTION_ERROR = (
    "An isolation exit code requires isolated command execution."
)
_INVALID_COMMAND_EXIT_CODE_ERROR = (
    "Command handler exit codes must be integers from 0 through 255."
)
_SIGNAL_TRAP_CONTEXT_ERROR = (
    "Signal traps are available only during CLI command execution."
)
_SIGNAL_TRAP_SIGNALS_ERROR = (
    "Signal traps support SIGINT, SIGTERM, and SIGQUIT where available."
)
_QUIT_SIGNAL = getattr(signal, "SIGQUIT", None)
_PROCESS_SIGNALS: tuple[signal.Signals, ...] = (
    signal.SIGINT,
    signal.SIGTERM,
    *((_QUIT_SIGNAL,) if isinstance(_QUIT_SIGNAL, signal.Signals) else ()),
)
_MAX_EXCEPTION_DETAILS = 8192
_APPLICATION_BOOTSTRAP_ERROR = "The application bootstrap could not be loaded."
_APPLICATION_FACTORY_ERROR = (
    "bootstrap/app.py must define a callable create_application."
)
_APPLICATION_FACTORY_RESULT_ERROR = (
    "The application factory must return a native Application."
)
_APPLICATION_FACTORY_LOCK = RLock()
_APPLICATION_MODULE_PREFIX = "_titanspan_application_"


def _is_supported_process_signal(value: object) -> TypeGuard[signal.Signals]:
    """Return whether a value is one of the process signals Console handles.

    Args:
        value: Signal value supplied to the public trap registration method.

    Returns:
        Whether the value is a supported signal enum member.
    """
    return isinstance(value, signal.Signals) and value in _PROCESS_SIGNALS


def _new_signal_traps() -> dict[
    signal.Signals,
    Callable[[signal.Signals], Awaitable[None] | None],
]:
    """Create an empty trap map with its signal and callback types.

    Returns:
        A fresh mapping for one CLI command execution.
    """
    return {}


@dataclass(frozen=True, slots=True)
class _CommandIsolation:
    """Retain the Cache lock policy for one isolatable command.

    The application Cache manager owns the backend lock and its lifecycle.
    """

    command_path: str
    ttl: float
    key: Callable[[Mapping[str, object]], str] | None


@dataclass(slots=True)
class _CommandSignalState:
    """Retain the process signal status for one CLI invocation.

    Programmatic execution does not install process signal handlers.
    """

    exit_code: int | None = None
    traps: dict[
        signal.Signals,
        Callable[[signal.Signals], Awaitable[None] | None],
    ] = field(default_factory=_new_signal_traps)


@dataclass(frozen=True, slots=True)
class _CommandExecution:
    """Carry execution policy through one Console dispatch.

    The value keeps application lifecycle and isolation options together.
    """

    command_path: str
    with_application: bool
    silent: bool
    isolation: _CommandIsolation | None
    isolated: bool
    isolation_exit_code: int
    signal_state: _CommandSignalState | None = None


_ACTIVE_COMMAND_SIGNAL_STATE: ContextVar[_CommandSignalState | None] = (
    ContextVar("titanspan_command_signal_state", default=None)
)


def _command_exception_status(
    error: BaseException,
    signal_state: _CommandSignalState | None,
) -> tuple[int | None, str | None]:
    """Map one command exception to its completion event fields.

    Args:
        error: Exception raised while executing the command.
        signal_state: Process signal state for a CLI invocation, if present.

    Returns:
        A signal status for signal cancellation, otherwise exception metadata.
    """
    if (
        signal_state is not None
        and signal_state.exit_code is not None
        and isinstance(error, anyio.get_cancelled_exc_class())
    ):
        return signal_state.exit_code, None
    return None, type(error).__name__


@dataclass(frozen=True, slots=True)
class _RegisteredCommand:
    """Retain one command's handler and explicit CLI inputs.

    Programmatic execution uses this metadata without running another parser.
    """

    handler: CommandHandler | type[ConsoleCommand]
    parameters: tuple[tuple[Parameter, Argument | Option], ...]
    with_application: bool
    description: str | None
    hidden: bool
    isolation: _CommandIsolation | None


@dataclass(slots=True)
class _RegistrationState:
    """Share duplicate detection across nested Console groups.

    The state belongs to one root Console and prevents child groups from
    creating conflicting command paths.
    """

    command_paths: set[str] = field(default_factory=set[str])
    group_paths: set[str] = field(default_factory=set[str])
    group_descriptions: dict[str, str | None] = field(
        default_factory=dict[str, str | None]
    )
    entry_points: set[tuple[str, str, str]] = field(
        default_factory=set[tuple[str, str, str]]
    )
    commands: dict[str, _RegisteredCommand] = field(
        default_factory=dict[str, _RegisteredCommand]
    )


class Console:
    """Own command registration and delegate parsing to the CLI backend.

    Commands use explicit ``Argument`` and ``Option`` metadata for values
    supplied by users. Other annotated parameters resolve from the active
    Application Container when the command runs.
    """

    def __init__(
        self,
        *,
        name: str = "titanspan",
        description: str = "Run application commands.",
        version: str | None = None,
        output: ConsoleOutput | None = None,
        application_factory: (
            Callable[[ServiceProvider], Application] | None
        ) = None,
        show_exception_details: bool = False,
        _state: _RegistrationState | None = None,
        _prefix: tuple[str, ...] = (),
        _register_framework_commands: bool = True,
    ) -> None:
        """Create a command host backed by a fresh or supplied Application.

        Args:
            name: CLI name shown in usage output.
            description: Root command description.
            version: Optional version value exposed as ``--version``.
            output: Native output service registered for each command.
            application_factory: Composition root that registers the supplied
                Console provider before Container composition.
            show_exception_details: Whether command failures include chained
                exception text and tracebacks in terminal output.
            _register_framework_commands: Internal switch used while the
                canonical CLI creates its framework command catalog.
        """
        self._name = name
        self._output = output if output is not None else TerminalOutput()
        self._application_factory = application_factory or _build_application
        self._show_exception_details = show_exception_details
        self._state = _state or _RegistrationState()
        self._prefix = _prefix
        self._backend = TyperBridge(
            name=name,
            description=description,
            version=version,
            version_output=self._output.write,
        )
        if _register_framework_commands and application_factory is not None:
            # Resolve after the CLI singleton has registered its own catalog.
            from titanspan.console.cli import (  # noqa: PLC0415
                console as framework_console,
            )

            if framework_console is not self:
                self._copy_command_catalog(framework_console)

    def command[HandlerT](  # noqa: PLR0913
        self,
        name: str,
        *,
        description: str | None = None,
        with_application: bool = True,
        isolatable: bool = False,
        isolation_ttl: float = _DEFAULT_ISOLATION_TTL,
        isolation_key: Callable[[Mapping[str, object]], str] | None = None,
        hidden: bool = False,
        aliases: Sequence[str] = (),
    ) -> Callable[[HandlerT], HandlerT]:
        """Register a handler and return it unchanged as a decorator.

        Args:
            name: Command name within the current group.
            description: Optional text shown in command help.
            with_application: Whether to start and stop Foundation per call.
            isolatable: Whether callers can request one active command run.
            isolation_ttl: Lock lease in seconds; defaults to one hour.
            isolation_key: Optional identifier derived from typed inputs.
            hidden: Whether to omit the command from generated help.
            aliases: Additional hidden command names for the same handler.

        Returns:
            A decorator that registers and preserves the original handler.

        Raises:
            CommandRegistrationError: If the command name is invalid or used.
        """

        def register(handler: HandlerT) -> HandlerT:
            """Register a handler without wrapping its public identity.

            The original object remains available to decorators and callers.
            """
            self.register_command(
                name,
                _coerce_handler(handler),
                description=description,
                with_application=with_application,
                isolatable=isolatable,
                isolation_ttl=isolation_ttl,
                isolation_key=isolation_key,
                hidden=hidden,
                aliases=aliases,
            )
            return handler

        return register

    def trap(
        self,
        signals: signal.Signals | Sequence[signal.Signals],
        callback: Callable[
            [signal.Signals],
            Awaitable[None] | None,
        ],
    ) -> None:
        """Register a CLI signal callback for the active command.

        Args:
            signals: One supported signal or a sequence of supported signals.
            callback: Sync or async callback receiving the signal value.

        Raises:
            ConsoleRuntimeError: If no CLI signal scope is active or a signal
                is unsupported on this platform.
        """
        received_signals: tuple[object, ...] = (
            (signals,)
            if isinstance(signals, signal.Signals)
            else tuple(signals)
        )
        if not received_signals:
            raise ConsoleRuntimeError(_SIGNAL_TRAP_SIGNALS_ERROR)
        for received_signal in received_signals:
            if not _is_supported_process_signal(received_signal):
                raise ConsoleRuntimeError(_SIGNAL_TRAP_SIGNALS_ERROR)
        state = _ACTIVE_COMMAND_SIGNAL_STATE.get()
        if state is None:
            raise ConsoleRuntimeError(_SIGNAL_TRAP_CONTEXT_ERROR)
        for received_signal in received_signals:
            state.traps[received_signal] = callback

    def register_command(  # noqa: PLR0913
        self,
        name: str,
        handler: CommandHandler | type[ConsoleCommand],
        *,
        description: str | None = None,
        with_application: bool = True,
        isolatable: bool = False,
        isolation_ttl: float = _DEFAULT_ISOLATION_TTL,
        isolation_key: Callable[[Mapping[str, object]], str] | None = None,
        hidden: bool = False,
        aliases: Sequence[str] = (),
    ) -> None:
        """Register a function or an injectable command class.

        Positional arguments and options require ``Annotated`` metadata.
        Remaining typed parameters are resolved through the application
        Container. Application-free commands must accept only CLI values.

        Args:
            name: Command name within the current group.
            handler: Function, callable object, or class with ``handle``.
            description: Optional text shown in command help.
            with_application: Whether to use Foundation lifecycle handling.
            isolatable: Whether callers can request one active command run.
            isolation_ttl: Lock lease in seconds; defaults to one hour.
            isolation_key: Optional identifier derived from typed inputs.
            hidden: Whether to omit the command from generated help.
            aliases: Additional hidden command names for the same handler.

        Raises:
            CommandRegistrationError: If the handler or name is invalid.
        """
        registrations = self._command_registrations(
            name,
            aliases,
            hidden,
        )
        target, command_class = _handler_target(handler)
        if command_class and not with_application:
            message = "Command classes require an active Application Container."
            raise CommandRegistrationError(message)
        handler_parameters = _parser_parameters(target, command_class)
        parser_parameters = handler_parameters
        isolation = _command_isolation(
            command_path=registrations[0][1],
            isolatable=isolatable,
            with_application=with_application,
            ttl=isolation_ttl,
            key=isolation_key,
        )
        if isolation is not None:
            _validate_isolation_parameters(target)
            parser_parameters = (
                *handler_parameters,
                *_isolation_parser_parameters(),
            )
        if not with_application:
            _validate_bootstrap_parameters(target, handler_parameters)
        self._validate_command_paths(registrations)

        error_path = registrations[0][1]
        try:
            for parser_name, command_path, is_hidden in registrations:
                error_path = command_path
                invoke: Callable[[dict[str, object]], None] = partial(
                    self._dispatch,
                    handler,
                    command_path=command_path,
                    with_application=with_application,
                    isolation=isolation,
                )

                self._backend.register_command(
                    parser_name,
                    invoke,
                    parser_parameters,
                    description=description,
                    hidden=is_hidden,
                )
        except Exception as error:
            message = (
                f"Could not register command [{error_path}] "
                f"({type(error).__name__})."
            )
            raise CommandRegistrationError(message) from error
        for _, command_path, is_hidden in registrations:
            self._state.command_paths.add(command_path)
            self._state.commands[command_path] = _RegisteredCommand(
                handler=handler,
                parameters=handler_parameters,
                with_application=with_application,
                description=description,
                hidden=is_hidden,
                isolation=isolation,
            )

    def add_group(
        self,
        name: str,
        *,
        description: str | None = None,
    ) -> Console:
        """Create a nested group that shares output and application policy.

        Args:
            name: Group name used in command paths.
            description: Optional group description.

        Returns:
            A child Console for registering commands and nested groups.

        Raises:
            CommandRegistrationError: If the group name is invalid or used.
        """
        group_name = self._validate_name(name)
        group_path = " ".join((*self._prefix, group_name))
        if (
            group_path in self._state.group_paths
            or group_path in self._state.command_paths
        ):
            message = f"Command group [{group_path}] is already registered."
            raise CommandRegistrationError(message)
        child = Console(
            name=f"{self._name} {group_name}",
            description=description or f"Commands for {group_name}.",
            output=self._output,
            application_factory=self._application_factory,
            _state=self._state,
            _prefix=(*self._prefix, group_name),
            _register_framework_commands=False,
        )
        try:
            self._backend.add_group(
                group_name,
                child._backend,
                description=description,
            )
        except Exception as error:
            message = (
                f"Could not register command group [{group_path}] "
                f"({type(error).__name__})."
            )
            raise CommandRegistrationError(message) from error
        self._state.group_paths.add(group_path)
        self._state.group_descriptions[group_path] = description
        return child

    def _copy_command_catalog(self, source: Console) -> None:
        """Copy canonical framework registrations into this parser instance.

        Args:
            source: CLI-owned catalog populated by built-in registrars.
        """
        groups: dict[tuple[str, ...], Console] = {(): self}
        group_paths = sorted(
            source._state.group_paths,
            key=lambda path: (path.count(" "), path),
        )
        for path in group_paths:
            parts = tuple(path.split(" "))
            parent = groups[parts[:-1]]
            groups[parts] = parent.add_group(
                parts[-1],
                description=source._state.group_descriptions.get(path),
            )
        for path, command in source._state.commands.items():
            isolation = command.isolation
            if isolation is not None and isolation.command_path != path:
                continue
            parts = tuple(path.split(" "))
            aliases: tuple[str, ...] = ()
            if isolation is not None:
                aliases = tuple(
                    alias_path.split(" ")[-1]
                    for alias_path, alias_command in (
                        source._state.commands.items()
                    )
                    if alias_command.isolation is isolation
                    and alias_path != path
                )
            groups[parts[:-1]].register_command(
                parts[-1],
                command.handler,
                description=command.description,
                with_application=command.with_application,
                isolatable=command.isolation is not None,
                isolation_ttl=(
                    _DEFAULT_ISOLATION_TTL
                    if isolation is None
                    else isolation.ttl
                ),
                isolation_key=(None if isolation is None else isolation.key),
                hidden=command.hidden,
                aliases=aliases,
            )

    def discover_commands(
        self,
        *,
        group: str = _COMMAND_ENTRY_POINT_GROUP,
    ) -> Console:
        """Load trusted installed command entry points in deterministic order.

        Discovery imports installed package code. Use only entry points from
        distributions trusted by the application owner.

        Args:
            group: Python entry-point group to inspect.

        Returns:
            This Console after discovered commands are registered.

        Raises:
            CommandDiscoveryError: If an entry point cannot load or register.
        """
        entries = sorted(
            entry_points(group=group),
            key=lambda entry: (entry.name, entry.value),
        )
        for entry in entries:
            identity = (group, entry.name, entry.value)
            if identity in self._state.entry_points:
                continue
            try:
                handler = _coerce_handler(entry.load())
                self.register_command(entry.name, handler)
            except Exception as error:
                message = (
                    f"Could not load command entry point [{entry.name}] "
                    f"({type(error).__name__})."
                )
                raise CommandDiscoveryError(message) from error
            self._state.entry_points.add(identity)
        return self

    def run(self) -> None:
        """Run the CLI parser against process arguments.

        Raises:
            ConsoleRuntimeError: If called from an active async runtime.
        """
        _ensure_process_runtime()
        self._backend.run()

    def invoke(
        self,
        arguments: Sequence[str],
        *,
        stdin: str | None = None,
    ) -> ConsoleResult:
        """Invoke one command synchronously and capture its terminal output.

        This method supports nested command groups and deterministic tests.
        It must run outside an active asynchronous runtime.

        Args:
            arguments: CLI argument vector, excluding the executable name.
            stdin: Optional text supplied to interactive prompts.

        Returns:
            The command status and captured output streams.

        Raises:
            ConsoleRuntimeError: If called from an active async runtime.
        """
        _ensure_process_runtime()
        code, stdout, stderr = self._backend.invoke(arguments, stdin=stdin)
        return ConsoleResult(code, stdout, stderr)

    async def execute_async(
        self,
        command_path: str,
        values: Mapping[str, object] | None = None,
        *,
        silent: bool = False,
        isolated: bool = False,
        isolation_exit_code: int = _DEFAULT_ISOLATION_EXIT_CODE,
    ) -> int:
        """Execute one registered command from an existing async runtime.

        This method skips CLI parsing. Supply typed Python values for declared
        command arguments and options. It reuses the active Application or
        owns a fresh Application lifecycle when no context is active.

        Args:
            command_path: Registered command path, with spaces between groups.
            values: Typed values for declared CLI parameters.
            silent: Suppress command output while preserving its status.
            isolated: Request an exclusive Cache-backed command run.
            isolation_exit_code: Status returned when another run is active.

        Returns:
            A process-style status code from the command handler.

        Raises:
            CommandInvocationError: If the command or values are invalid.
            ConsoleRuntimeError: If the active application context is invalid.
        """
        registration = self._state.commands.get(command_path)
        if registration is None:
            raise CommandInvocationError(_UNKNOWN_COMMAND_ERROR)
        command_values = self._validate_programmatic_values(
            registration,
            {} if values is None else values,
        )
        _validate_isolation_request(isolated, isolation_exit_code)
        if isolated and registration.isolation is None:
            raise CommandInvocationError(_ISOLATION_DISABLED_ERROR)
        try:
            return await self._execute(
                registration.handler,
                command_values,
                _CommandExecution(
                    command_path=command_path,
                    with_application=registration.with_application,
                    silent=silent,
                    isolation=registration.isolation,
                    isolated=isolated,
                    isolation_exit_code=isolation_exit_code,
                ),
            )
        except ConsoleExitError as exit_request:
            return exit_request.code
        except ConsoleRuntimeError:
            raise
        except Exception as error:
            if not silent:
                self._output.write_error(
                    self._failure_message(command_path, error),
                )
            return 1

    def execute_sync(
        self,
        command_path: str,
        values: Mapping[str, object] | None = None,
        *,
        silent: bool = False,
        isolated: bool = False,
        isolation_exit_code: int = _DEFAULT_ISOLATION_EXIT_CODE,
    ) -> int:
        """Execute a nested command from a synchronous command handler.

        Synchronous handlers run in an AnyIO worker thread. This method
        returns to that handler's existing runtime and preserves its active
        Application. Async handlers should await :meth:`execute_async`.

        Args:
            command_path: Registered command path, with spaces between groups.
            values: Typed values for declared command arguments and options.
            silent: Suppress command output while preserving its status.
            isolated: Request an exclusive Cache-backed command run.
            isolation_exit_code: Status returned when another run is active.

        Returns:
            A process-style status code from the command handler.

        Raises:
            ConsoleRuntimeError: If called outside a Console worker thread.
        """
        try:
            return anyio.from_thread.run(
                partial(
                    self.execute_async,
                    command_path,
                    values,
                    silent=silent,
                    isolated=isolated,
                    isolation_exit_code=isolation_exit_code,
                ),
            )
        except anyio.NoEventLoopError as error:
            raise ConsoleRuntimeError(_NESTED_SYNC_RUNTIME_ERROR) from error

    @property
    def output(self) -> ConsoleOutput:
        """Return the configured output contract.

        Bootstrap commands use this object before application construction.
        """
        active = _ACTIVE_CONSOLE.get()
        if active is not None:
            return active._output  # noqa: SLF001  # Bind built-ins to caller.
        return self._output

    @property
    def command_names(self) -> tuple[str, ...]:
        """Return registered command paths in deterministic order.

        Nested group names use a single space between path segments.
        """
        return tuple(sorted(self._state.command_paths))

    def _dispatch(
        self,
        handler: CommandHandler | type[ConsoleCommand],
        values: Mapping[str, object],
        command_path: str,
        *,
        with_application: bool,
        isolation: _CommandIsolation | None,
    ) -> None:
        """Run a command and map native failures to process exit statuses.

        Args:
            handler: Function, callable object, or injectable command class.
            values: Parsed CLI values passed by parameter name.
            command_path: Full group and command path for diagnostics.
            with_application: Whether Foundation owns command execution.
            isolation: Optional Cache lock policy for this command.
        """
        try:
            _ensure_process_runtime()
            command_values = dict(values)
            isolated = False
            isolation_exit_code = _DEFAULT_ISOLATION_EXIT_CODE
            if isolation is not None:
                isolated = cast(
                    "bool",
                    command_values.pop(_ISOLATED_PARAMETER_NAME, False),
                )
                isolation_exit_code = cast(
                    "int",
                    command_values.pop(
                        _ISOLATION_EXIT_CODE_PARAMETER_NAME,
                        _DEFAULT_ISOLATION_EXIT_CODE,
                    ),
                )
                _validate_isolation_request(isolated, isolation_exit_code)
            signal_state = _CommandSignalState()
            exit_code = anyio.run(
                self._execute_cli_command,
                handler,
                command_values,
                _CommandExecution(
                    command_path=command_path,
                    with_application=with_application,
                    silent=False,
                    isolation=isolation,
                    isolated=isolated,
                    isolation_exit_code=isolation_exit_code,
                    signal_state=signal_state,
                ),
            )
        except ConsoleExitError as exit_request:
            self._backend.exit(exit_request.code)
        except Exception as error:
            self._output.write_error(self._failure_message(command_path, error))
            self._backend.exit(1)
        else:
            if exit_code != 0:
                self._backend.exit(exit_code)

    async def _execute_cli_command(
        self,
        handler: CommandHandler | type[ConsoleCommand],
        values: dict[str, object],
        execution: _CommandExecution,
    ) -> int:
        """Run a process command with cooperative POSIX signal handling.

        Args:
            handler: Function, callable object, or injectable command class.
            values: Parsed CLI values passed by parameter name.
            execution: Application, output, isolation, and signal policy.

        Returns:
            The command status or the standard status for a received signal.
        """
        signal_state = execution.signal_state
        if (
            signal_state is None
            or sys.platform == "win32"
            or current_thread() is not main_thread()
        ):
            return await self._execute(handler, values, execution)

        receiver_ready = anyio.Event()
        signal_scope = anyio.CancelScope()
        result = 0
        command_error: BaseException | None = None

        async def receive_process_signal() -> None:
            """Cancel the command after registering process signal handlers.

            The receiver runs only around the synchronous CLI entry point.
            """
            with anyio.open_signal_receiver(
                *_PROCESS_SIGNALS,
            ) as received_signals:
                receiver_ready.set()
                async for received_signal in received_signals:
                    callback = signal_state.traps.get(received_signal)
                    if callback is not None:
                        callback_result = callback(received_signal)
                        if isawaitable(callback_result):
                            await callback_result
                        continue
                    signal_state.exit_code = (
                        _SIGNAL_EXIT_OFFSET + received_signal.value
                    )
                    signal_scope.cancel()
                    return

        token = _ACTIVE_COMMAND_SIGNAL_STATE.set(signal_state)
        try:
            async with anyio.create_task_group() as task_group:
                task_group.start_soon(receive_process_signal)
                await receiver_ready.wait()
                try:
                    with signal_scope:
                        result = await self._execute(handler, values, execution)
                except BaseException as error:
                    command_error = error
                finally:
                    task_group.cancel_scope.cancel()
        finally:
            _ACTIVE_COMMAND_SIGNAL_STATE.reset(token)

        if command_error is not None:
            raise command_error
        if signal_state.exit_code is not None:
            return signal_state.exit_code
        return result

    def _failure_message(
        self,
        command_path: str,
        error: Exception,
    ) -> str:
        """Build a safe terminal message for one command failure.

        Args:
            command_path: Registered command path without invocation values.
            error: Exception raised while running the command.

        Returns:
            A classified message with optional bounded developer details.
        """
        message = f"Command [{command_path}] failed ({type(error).__name__})."
        if not self._show_exception_details:
            return message
        details = "".join(format_exception(error))
        if len(details) > _MAX_EXCEPTION_DETAILS:
            details = details[:_MAX_EXCEPTION_DETAILS] + "\n[TRUNCATED]"
        return f"{message}\n{details}"

    async def _execute(
        self,
        handler: CommandHandler | type[ConsoleCommand],
        values: dict[str, object],
        execution: _CommandExecution,
    ) -> int:
        """Run one command with context-local Console output selection.

        Args:
            handler: Function, callable object, or injectable command class.
            values: Parsed command values keyed by parameter name.
            execution: Application, output, and isolation policy for this call.
        """
        is_root_execution = _ACTIVE_CONSOLE.get() is None
        token = _ACTIVE_CONSOLE.set(self)
        starting_token = (
            _CONSOLE_STARTING_DISPATCHED.set(False)
            if is_root_execution
            else None
        )
        try:
            return await self._execute_command(
                handler,
                values,
                execution,
            )
        finally:
            if starting_token is not None:
                _CONSOLE_STARTING_DISPATCHED.reset(starting_token)
            _ACTIVE_CONSOLE.reset(token)

    async def _execute_command(
        self,
        handler: CommandHandler | type[ConsoleCommand],
        values: dict[str, object],
        execution: _CommandExecution,
    ) -> int:
        """Resolve injected values and execute through Foundation lifecycle.

        Args:
            handler: Registered callable or command class.
            values: Parsed command values keyed by parameter name.
            execution: Application, output, and isolation policy for this call.
        """
        if not execution.with_application:
            result = await self._execute_without_application(handler, values)
            return _command_exit_code(result)

        application, owns_application = self._application_for_execution()

        async def operation() -> int:
            """Resolve a command class and invoke its handler.

            Foundation owns application context and resource cleanup.
            """
            dispatcher = application.container.make(EventDispatcher)
            await self._dispatch_console_starting(dispatcher)
            await dispatcher.dispatch_async(
                CommandStarting(execution.command_path)
            )
            exit_code: int | None = 0
            exception_type: str | None = None
            try:
                async with AsyncExitStack() as stack:
                    if execution.silent:
                        await stack.enter_async_context(
                            application.container.override(
                                {
                                    ConsoleOutput: SilentConsoleOutput(
                                        self._output,
                                    ),
                                }
                            )
                        )
                    if execution.isolation is not None and execution.isolated:
                        result = await self._invoke_isolated(
                            application,
                            handler,
                            values,
                            execution.command_path,
                            execution.isolation,
                            execution.isolation_exit_code,
                        )
                    else:
                        result = await self._invoke_handler(
                            application,
                            handler,
                            values,
                        )
                    result_status = _command_exit_code(result)
                    exit_code = result_status
                    return result_status
            except ConsoleExitError as error:
                exit_code = error.code
                raise
            except KeyboardInterrupt as error:
                exit_code = _INTERRUPTED_EXIT_CODE
                exception_type = type(error).__name__
                raise
            except Exception as error:
                exit_code = 1
                exception_type = type(error).__name__
                application.report_exception(
                    error,
                    context={
                        "component": "console",
                        "command": execution.command_path,
                    },
                )
                raise
            except BaseException as error:
                exit_code, exception_type = _command_exception_status(
                    error,
                    execution.signal_state,
                )
                raise
            finally:
                with anyio.CancelScope(shield=True):
                    await dispatcher.dispatch_async(
                        CommandFinished(
                            execution.command_path,
                            exit_code,
                            exception_type,
                        )
                    )

        if owns_application:
            return await application.run(operation)
        return await operation()

    async def _dispatch_console_starting(
        self,
        dispatcher: EventDispatcher,
    ) -> None:
        """Dispatch one startup event per root application-aware execution.

        Args:
            dispatcher: Application-owned event dispatcher for this command.
        """
        if _CONSOLE_STARTING_DISPATCHED.get():
            return
        await dispatcher.dispatch_async(ConsoleStarting(self.command_names))
        _CONSOLE_STARTING_DISPATCHED.set(True)

    async def _invoke_isolated(
        self,
        application: Application,
        handler: CommandHandler | type[ConsoleCommand],
        values: dict[str, object],
        command_path: str,
        isolation: _CommandIsolation,
        isolation_exit_code: int,
    ) -> object:
        """Run one handler while holding its application Cache lock.

        Args:
            application: Active Application that owns Cache and output.
            handler: Registered function, callable object, or command class.
            values: Explicit CLI values before dependency injection.
            command_path: Trusted command path used for the default key.
            isolation: Lease duration and optional input-derived identity.
            isolation_exit_code: Status returned when the lock is already held.

        Returns:
            The handler result when this invocation acquires the lock.

        Raises:
            ConsoleExitError: If another invocation owns the isolation key.
            CommandInvocationError: If the identity is invalid.
        """
        identity: object = (
            command_path if isolation.key is None else isolation.key(values)
        )
        if (
            type(identity) is not str
            or not identity
            or len(identity) > _MAX_ISOLATION_KEY_LENGTH
        ):
            raise CommandInvocationError(_ISOLATION_KEY_ERROR)
        digest = sha256(
            f"{isolation.command_path}\0{identity}".encode(
                "utf-8",
                errors="surrogatepass",
            )
        ).hexdigest()
        cache = await application.container.make_async(CacheManager)
        lock = cache.lock(
            f"console:isolation:{digest}",
            ttl=isolation.ttl,
        )
        acquired = False
        try:
            async with lock.block_async(0):
                acquired = True
                return await self._invoke_handler(
                    application,
                    handler,
                    values,
                )
        except CacheLockTimeoutError:
            if acquired:
                raise
            output = application.container.make(ConsoleOutput)
            output.write(f"Command [{command_path}] is already running.")
            raise ConsoleExitError(isolation_exit_code) from None

    async def _invoke_handler(
        self,
        application: Application,
        handler: CommandHandler | type[ConsoleCommand],
        values: dict[str, object],
    ) -> object:
        """Resolve and invoke one handler through the Application Container.

        Args:
            application: Active Application that owns dependency resolution.
            handler: Registered function, callable object, or command class.
            values: Parsed or programmatic CLI inputs.

        Returns:
            The value returned by the handler.
        """
        if _is_command_class(handler):
            if iscoroutinefunction(handler.handle):
                command = await application.container.make_async(handler)
                return await application.container.call_async(
                    command.handle,
                    values,
                )

            command_type = handler

            def run_sync_command() -> object:
                """Construct and run a sync command in one worker.

                Returns:
                    The command handler result.
                """
                command = application.container.make(command_type)
                return application.container.call(command.handle, values)

            return await anyio.to_thread.run_sync(
                run_sync_command,
                abandon_on_cancel=False,
            )

        callback = _callable_target(handler)
        if iscoroutinefunction(callback):
            return await application.container.call_async(callback, values)
        return await anyio.to_thread.run_sync(
            application.container.call,
            callback,
            values,
            abandon_on_cancel=False,
        )

    def _application_for_execution(self) -> tuple[Application, bool]:
        """Select the current app or create one owned by this command.

        Returns:
            The Application and whether this invocation owns its lifecycle.

        Raises:
            ConsoleRuntimeError: If the active context is not a valid native
                Application binding.
        """
        active = active_application_context()
        if active is None:
            provider = ConsoleServiceProvider(self._output, console=self)
            return self._application_factory(provider), True
        if (
            isinstance(active.application, Application)
            and active.container is active.application.container
        ):
            return active.application, False
        raise ConsoleRuntimeError(_INVALID_ACTIVE_APPLICATION_ERROR)

    async def _execute_without_application(
        self,
        handler: CommandHandler | type[ConsoleCommand],
        values: dict[str, object],
    ) -> object:
        """Run a synchronous or async bootstrap handler without DI.

        Args:
            handler: Registered bootstrap callable.
            values: Parsed CLI values keyed by parameter name.

        Raises:
            CommandRegistrationError: If a class handler is used.
        """
        if _is_command_class(handler):
            message = (
                "Application-free commands must be registered as functions."
            )
            raise CommandRegistrationError(message)
        callback = _callable_target(handler)
        if iscoroutinefunction(callback):
            result = callback(**values)
        else:
            result = await anyio.to_thread.run_sync(
                partial(callback, **values),
                abandon_on_cancel=False,
            )
        if isawaitable(result):
            return await result
        return result

    @staticmethod
    def _validate_programmatic_values(
        registration: _RegisteredCommand,
        values: Mapping[str, object],
    ) -> dict[str, object]:
        """Require supplied values to match declared CLI parameters.

        Args:
            registration: Command registration with explicit CLI parameters.
            values: Values supplied by a Python caller.

        Returns:
            A shallow copy safe for one command invocation.

        Raises:
            CommandInvocationError: If a value is unknown or required input is
                missing.
        """
        parameters = tuple(
            parameter for parameter, _ in registration.parameters
        )
        declared = {parameter.name for parameter in parameters}
        if any(name not in declared for name in values):
            raise CommandInvocationError(_INVALID_COMMAND_VALUES_ERROR)
        missing = sorted(
            parameter.name
            for parameter in parameters
            if parameter.default is Parameter.empty
            and parameter.name not in values
        )
        if missing:
            missing_names = ", ".join(missing)
            message = (
                "Programmatic command values are missing required inputs: "
                f"{missing_names}."
            )
            raise CommandInvocationError(message)
        return dict(values)

    def _validate_name(self, name: str) -> str:
        """Validate one path segment before passing it to the parser.

        Args:
            name: Command or group name.

        Returns:
            The unchanged validated name.

        Raises:
            CommandRegistrationError: If the name is empty or contains spaces.
        """
        if (
            not name
            or name.strip() != name
            or any(char.isspace() for char in name)
        ):
            message = "Command and group names must be non-empty single tokens."
            raise CommandRegistrationError(message)
        return name

    def _command_registrations(
        self,
        name: str,
        aliases: Sequence[str],
        hidden: bool,
    ) -> list[tuple[str, str, bool]]:
        """Validate one primary command and build its parser registrations.

        Args:
            name: Public command name within this group.
            aliases: Additional names mapped to the same handler.
            hidden: Whether the primary command is omitted from help.

        Returns:
            Parser name, full command path, and help visibility for each path.

        Raises:
            CommandRegistrationError: If aliases are invalid or duplicated.
        """
        command_name = self._validate_name(name)
        if isinstance(aliases, str):
            message = "Command aliases must be a sequence of names."
            raise CommandRegistrationError(message)
        alias_names = tuple(self._validate_name(alias) for alias in aliases)
        if command_name in alias_names or len(set(alias_names)) != len(
            alias_names
        ):
            message = "Command aliases must be unique and exclude the name."
            raise CommandRegistrationError(message)
        registrations = [
            (
                command_name,
                " ".join((*self._prefix, command_name)),
                hidden,
            ),
        ]
        registrations.extend(
            (
                alias,
                " ".join((*self._prefix, alias)),
                True,
            )
            for alias in alias_names
        )
        return registrations

    def _validate_command_paths(
        self,
        registrations: Sequence[tuple[str, str, bool]],
    ) -> None:
        """Reject paths that conflict with an existing command or group.

        Args:
            registrations: Candidate parser paths for one registration call.

        Raises:
            CommandRegistrationError: If a candidate path is already in use.
        """
        for _, command_path, _ in registrations:
            if (
                command_path in self._state.command_paths
                or command_path in self._state.group_paths
            ):
                message = (
                    f"Command path [{command_path}] is already registered."
                )
                raise CommandRegistrationError(message)

    _name: str
    _output: ConsoleOutput
    _show_exception_details: bool
    _application_factory: Callable[[ServiceProvider], Application]
    _state: _RegistrationState
    _prefix: tuple[str, ...]
    _backend: TyperBridge


_ACTIVE_CONSOLE: ContextVar[Console | None] = ContextVar(
    "titanspan_active_console",
    default=None,
)
_CONSOLE_STARTING_DISPATCHED: ContextVar[bool] = ContextVar(
    "titanspan_console_starting_dispatched",
    default=False,
)


def _build_application(provider: ServiceProvider) -> Application:
    """Build an application that owns the current command output service.

    Args:
        provider: Console provider registered with the application builder.

    Returns:
        A not-yet-started application with one canonical Container.
    """
    base_path = Path.cwd().resolve()
    application_factory = _load_application_factory(base_path)
    if application_factory is not None:
        application = application_factory(provider)
        if not isinstance(application, Application):
            raise ConsoleRuntimeError(_APPLICATION_FACTORY_RESULT_ERROR)
        return application
    return (
        Application.builder()
        .with_base_path(base_path)
        .discover_providers()
        .with_service_provider(provider)
        .build()
    )


def _load_application_factory(
    base_path: Path,
) -> Callable[[ServiceProvider], object] | None:
    """Load the trusted factory at the fixed application bootstrap path.

    Args:
        base_path: Resolved root selected by the command process.

    Returns:
        The conventional factory or None when no bootstrap file exists.

    Raises:
        ConsoleRuntimeError: If the file is outside the root, invalid, or
            fails while loading.
    """
    candidate = base_path / "bootstrap" / "app.py"
    if not candidate.is_file():
        return None
    try:
        bootstrap_path = candidate.resolve(strict=True)
        bootstrap_path.relative_to(base_path)
    except (OSError, ValueError) as error:
        raise ConsoleRuntimeError(_APPLICATION_BOOTSTRAP_ERROR) from error

    identity = sha256(str(base_path).encode("utf-8")).hexdigest()[:16]
    package_name = f"{_APPLICATION_MODULE_PREFIX}{identity}"
    module_name = f"{package_name}.app"
    with _APPLICATION_FACTORY_LOCK:
        module = sys.modules.get(module_name)
        if module is None:
            module = _import_application_module(
                package_name,
                module_name,
                bootstrap_path,
            )
            sys.modules[module_name] = module
        factory = getattr(module, "create_application", None)
        if not callable(factory):
            _remove_application_package(package_name)
            raise ConsoleRuntimeError(_APPLICATION_FACTORY_ERROR)
        return cast("Callable[[ServiceProvider], object]", factory)


def _import_application_module(
    package_name: str,
    module_name: str,
    bootstrap_path: Path,
) -> ModuleType:
    """Import one bootstrap module in its own package namespace.

    Args:
        package_name: Root-specific private package name.
        module_name: Module name nested under the private package.
        bootstrap_path: Validated ``bootstrap/app.py`` path.

    Returns:
        The loaded trusted bootstrap module.

    Raises:
        ConsoleRuntimeError: If Python cannot create or execute the module.
    """
    package_spec = ModuleSpec(package_name, loader=None, is_package=True)
    package_spec.submodule_search_locations = [str(bootstrap_path.parent)]
    sys.modules[package_name] = module_from_spec(package_spec)
    module_spec = spec_from_file_location(module_name, bootstrap_path)
    if module_spec is None or module_spec.loader is None:
        _remove_application_package(package_name)
        raise ConsoleRuntimeError(_APPLICATION_BOOTSTRAP_ERROR)
    module = module_from_spec(module_spec)
    sys.modules[module_name] = module
    try:
        module_spec.loader.exec_module(module)
    except Exception as error:
        _remove_application_package(package_name)
        raise ConsoleRuntimeError(_APPLICATION_BOOTSTRAP_ERROR) from error
    return module


def _remove_application_package(package_name: str) -> None:
    """Remove a failed bootstrap and all modules loaded beneath its package.

    Args:
        package_name: Private namespace created for one application root.
    """
    for name in tuple(sys.modules):
        if name == package_name or name.startswith(f"{package_name}."):
            del sys.modules[name]


def _handler_target(
    handler: CommandHandler | type[ConsoleCommand],
) -> tuple[Callable[..., object], bool]:
    """Select the callable whose signature defines injection and arguments.

    Args:
        handler: Registered function, callable object, or command class.

    Returns:
        The signature source and whether Container must construct a class.

    Raises:
        CommandRegistrationError: If the handler cannot be inspected.
    """
    if _is_command_class(handler):
        target = getattr(handler, "handle", None)
        if not callable(target):
            message = "Command classes must define a callable handle method."
            raise CommandRegistrationError(message)
        return target, True
    if isclass(handler):
        message = "Command classes must define a callable handle method."
        raise CommandRegistrationError(message)
    if not _is_callable_handler(handler):
        message = "Command handlers must be callable."
        raise CommandRegistrationError(message)
    return handler, False


def _command_isolation(
    *,
    command_path: str,
    isolatable: bool,
    with_application: bool,
    ttl: float,
    key: Callable[[Mapping[str, object]], str] | None,
) -> _CommandIsolation | None:
    """Validate and retain one Cache-backed command isolation policy.

    Args:
        command_path: Canonical path shared by aliases of this command.
        isolatable: Whether callers may request an exclusive run.
        with_application: Whether Foundation provides Cache services.
        ttl: Maximum lock lease in seconds.
        key: Optional identity derived from typed command inputs.

    Returns:
        The immutable policy, or ``None`` for ordinary commands.

    Raises:
        CommandRegistrationError: If the policy cannot use Cache safely.
    """
    if not isolatable:
        if key is not None or ttl != _DEFAULT_ISOLATION_TTL:
            message = "Isolation settings require isolatable=True."
            raise CommandRegistrationError(message)
        return None
    if not with_application:
        raise CommandRegistrationError(_ISOLATION_REQUIRED_ERROR)
    if type(ttl) not in (int, float) or not isfinite(ttl) or ttl <= 0:
        message = "Isolation lock duration must be a finite positive number."
        raise CommandRegistrationError(message)
    return _CommandIsolation(command_path, float(ttl), key)


def _validate_isolation_parameters(
    target: Callable[..., object],
) -> None:
    """Reserve parser parameter names used for isolation controls.

    Args:
        target: Handler signature inspected during registration.

    Raises:
        CommandRegistrationError: If a handler declares an internal name.
    """
    reserved = {
        _ISOLATED_PARAMETER_NAME,
        _ISOLATION_EXIT_CODE_PARAMETER_NAME,
    }
    if reserved.intersection(signature(target).parameters):
        raise CommandRegistrationError(_ISOLATION_PARAMETERS_ERROR)


def _isolation_parser_parameters() -> tuple[
    tuple[Parameter, Argument | Option],
    tuple[Parameter, Argument | Option],
]:
    """Describe the parser-only lock controls for isolatable commands.

    Returns:
        An optional isolation flag and its busy exit-status override.
    """
    return (
        (
            Parameter(
                _ISOLATED_PARAMETER_NAME,
                Parameter.KEYWORD_ONLY,
                default=False,
                annotation=bool,
            ),
            Option(
                "--isolated",
                description=(
                    "Skip execution when the command is already active."
                ),
            ),
        ),
        (
            Parameter(
                _ISOLATION_EXIT_CODE_PARAMETER_NAME,
                Parameter.KEYWORD_ONLY,
                default=_DEFAULT_ISOLATION_EXIT_CODE,
                annotation=int,
            ),
            Option(
                "--isolation-exit-code",
                description="Set the status when another run owns the lock.",
            ),
        ),
    )


def _validate_isolation_exit_code(exit_code: int) -> None:
    """Require a valid process status for a contended isolation lock.

    Args:
        exit_code: Status returned when an active command owns the lock.

    Raises:
        CommandInvocationError: If the status is outside the process range.
    """
    if type(exit_code) is not int or not 0 <= exit_code <= (
        _MAX_PROCESS_EXIT_CODE
    ):
        raise CommandInvocationError(_INVALID_ISOLATION_EXIT_CODE_ERROR)


def _command_exit_code(result: object) -> int:
    """Translate a command's integer result into a process status.

    Args:
        result: Value returned by a command handler.

    Returns:
        The validated integer status, or zero for other return values.

    Raises:
        CommandInvocationError: If an integer is outside the process range.
    """
    if type(result) is not int:
        return 0
    if not 0 <= result <= _MAX_PROCESS_EXIT_CODE:
        raise CommandInvocationError(_INVALID_COMMAND_EXIT_CODE_ERROR)
    return result


def _validate_isolation_request(isolated: bool, exit_code: int) -> None:
    """Validate one invocation's lock request and busy status.

    Args:
        isolated: Whether the invocation requests a Cache lock.
        exit_code: Status returned when a different run owns the lock.

    Raises:
        CommandInvocationError: If the status is invalid or unused.
    """
    _validate_isolation_exit_code(exit_code)
    if not isolated and exit_code != _DEFAULT_ISOLATION_EXIT_CODE:
        raise CommandInvocationError(_ISOLATION_OPTION_ERROR)


def _parser_parameters(
    target: Callable[..., object],
    command_class: bool,
) -> tuple[tuple[Parameter, Argument | Option], ...]:
    """Select typed CLI parameters and leave service values for Container.

    Args:
        target: Function, callable instance, or command ``handle`` method.
        command_class: Whether the source is an unbound command method.

    Returns:
        Explicit command-line parameter declarations.

    Raises:
        CommandRegistrationError: If annotations or parameter kinds are invalid.
    """
    try:
        target_signature = signature(target)
        try:
            hints = get_type_hints(target, include_extras=True)
        except TypeError:
            # ``signature`` accepts callable instances, but ``get_type_hints``
            # requires their bound ``__call__`` method.
            hints = get_type_hints(target.__call__, include_extras=True)
    except (NameError, TypeError, ValueError) as error:
        message = f"Could not inspect command handler ({type(error).__name__})."
        raise CommandRegistrationError(message) from error

    parameters: list[tuple[Parameter, Argument | Option]] = []
    signature_parameters = tuple(target_signature.parameters.values())
    for index, parameter in enumerate(signature_parameters):
        if command_class and index == 0 and parameter.name in {"self", "cls"}:
            continue
        if parameter.kind not in {
            Parameter.POSITIONAL_OR_KEYWORD,
            Parameter.KEYWORD_ONLY,
        }:
            message = (
                "Command handlers must use named positional or keyword-only "
                "parameters."
            )
            raise CommandRegistrationError(message)
        annotation = hints.get(parameter.name, parameter.annotation)
        declaration = _cli_parameter(parameter, annotation)
        if declaration is not None:
            parameters.append(declaration)
    return tuple(parameters)


def _cli_parameter(
    parameter: Parameter,
    annotation: object,
) -> tuple[Parameter, Argument | Option] | None:
    """Validate one handler parameter and return its CLI declaration.

    Args:
        parameter: Inspected handler parameter.
        annotation: Resolved type and optional ``Annotated`` metadata.

    Returns:
        The parser parameter and its metadata, or ``None`` for injection.

    Raises:
        CommandRegistrationError: If required annotation or CLI metadata is
            invalid.
    """
    if annotation is Parameter.empty and parameter.default is Parameter.empty:
        message = (
            f"Required command parameter [{parameter.name}] needs a type "
            "annotation."
        )
        raise CommandRegistrationError(message)
    if get_origin(annotation) is not Annotated:
        return None

    parts = get_args(annotation)
    metadata = [
        item for item in parts[1:] if isinstance(item, (Argument, Option))
    ]
    if len(metadata) > 1:
        message = (
            f"Command parameter [{parameter.name}] has multiple CLI "
            "declarations."
        )
        raise CommandRegistrationError(message)
    if not metadata:
        return None
    parameter_type = parts[0]
    if parameter_type is Signature.empty:
        message = f"Command parameter [{parameter.name}] requires a type."
        raise CommandRegistrationError(message)
    return parameter.replace(annotation=parameter_type), metadata[0]


def _validate_bootstrap_parameters(
    target: Callable[..., object],
    cli_parameters: tuple[tuple[Parameter, Argument | Option], ...],
) -> None:
    """Require explicit CLI metadata for each bootstrap command value.

    Args:
        target: Bootstrap function with its inspected parameter signature.
        cli_parameters: Parameters declared with native CLI metadata.

    Raises:
        CommandRegistrationError: If a required value has no CLI declaration.
    """
    declared_names = {parameter.name for parameter, _ in cli_parameters}
    for parameter in signature(target).parameters.values():
        if (
            parameter.default is Parameter.empty
            and parameter.name not in declared_names
        ):
            message = (
                "Application-free commands must mark every required "
                "parameter with explicit CLI metadata."
            )
            raise CommandRegistrationError(message)


def _ensure_process_runtime() -> None:
    """Reject synchronous CLI entry from inside an active async runtime.

    Raises:
        ConsoleRuntimeError: If an AnyIO task is already active.
    """
    try:
        anyio.get_current_task()
    except RuntimeError:
        return
    raise ConsoleRuntimeError(_APPLICATION_RUNTIME_ERROR)


def _is_command_class(
    candidate: object,
) -> TypeGuard[type[ConsoleCommand]]:
    """Recognize command classes through their declared handler method.

    Construction remains the responsibility of the native Container.
    """
    return isclass(candidate) and callable(getattr(candidate, "handle", None))


def _is_callable_handler(candidate: object) -> TypeGuard[CommandHandler]:
    """Recognize functions and callable instances at plugin boundaries.

    Entry-point values are validated before parser registration.
    """
    return callable(candidate)


def _coerce_handler(
    candidate: object,
) -> CommandHandler | type[ConsoleCommand]:
    """Validate one dynamically loaded command before registration.

    Args:
        candidate: Object returned by a trusted entry point.

    Returns:
        A callable handler or class with a callable ``handle`` method.

    Raises:
        CommandRegistrationError: If the entry point returns another object.
    """
    if _is_command_class(candidate) or (
        not isclass(candidate) and _is_callable_handler(candidate)
    ):
        return candidate
    message = "Command entry points must return a callable or command class."
    raise CommandRegistrationError(message)


def _callable_target(handler: CommandHandler) -> CommandHandler:
    """Expose callable-object annotations through its bound method.

    Args:
        handler: Registered function, method, or callable instance.

    Returns:
        A function or bound method that the Container can inspect.
    """
    if isroutine(handler):
        return handler
    return handler.__call__


__all__ = ["Console"]
