"""Verify Console uses the canonical application service registry.

Tests exercise the production parser, provider, Container, and Foundation
lifecycle together.
"""

import os
import select
import signal
import subprocess
import sys
from collections.abc import AsyncIterator, Generator
from contextlib import contextmanager
from io import StringIO
from pathlib import Path
from threading import Event as ThreadEvent
from types import SimpleNamespace
from typing import Annotated

import anyio
import pytest
from prompt_toolkit.application.current import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import create_output

from titanspan import app
from titanspan._application_context import (
    active_application_context,
    bind_application_context,
)
from titanspan.console import (
    Argument,
    CommandFinished,
    CommandInvocationError,
    CommandRegistrationError,
    CommandStarting,
    Console,
    ConsoleExitError,
    ConsoleRuntimeError,
    ConsoleServiceProvider,
    ConsoleStarting,
    Option,
    TerminalOutput,
)
from titanspan.console.testing import ConsoleTester
from titanspan.contracts import (
    CommandRegistrar,
    ConfigRepository,
    ConsoleOutput,
    EventDispatcher,
    ServiceProvider,
    ServiceRegistry,
)
from titanspan.facades import Config
from titanspan.foundation import Application

pytestmark = pytest.mark.integration
_APPLICATION_NAME = "Console integration"
_UNEXPECTED_FACTORY_MESSAGE = "Active execution created another app."
_COMMAND_FAILURE_SENTINEL = "synthetic-command-error-marker"
_LIFECYCLE_EXIT_CODE = 7
_INTERRUPT_EXIT_CODE = 130
_ISOLATION_BUSY_EXIT_CODE = 12
_PROGRAMMATIC_EXIT_CODE = 17
_NESTED_COMMAND_COUNT = 2
_EXPECTED_CONSOLE_START_COUNT = 2
_EXPECTED_TRAPPED_SIGNAL_COUNT = 2
_TEMPORARY_COMMAND_FAILURE = "temporary failure"
_EXPECTED_MIGRATION_ATTEMPTS = 2
_PROCESS_READY_TIMEOUT_SECONDS = 10
_PROCESS_SHUTDOWN_TIMEOUT_SECONDS = 10
_SIGTERM_EXIT_CODE = 143
_SIGNAL_TEST_START_TIMEOUT_ERROR = "Command did not start before timeout."
_SIGTERM_SMOKE_SCRIPT = """
import anyio
from titanspan.console import CommandFinished, Console
from titanspan.contracts.events import EventDispatcher
from titanspan.contracts.foundation import ServiceProvider
from titanspan.foundation import Application

finished = []

def make_application(provider: ServiceProvider) -> Application:
    application = (
        Application.builder().with_service_provider(provider).build()
    )
    application.container.make(EventDispatcher).listen(
        CommandFinished,
        finished.append,
    )
    def shutdown() -> None:
        status = finished[0].exit_code if finished else "missing"
        print(f"FINISHED {status}", flush=True)
    application.on_shutdown(shutdown)
    return application

console = Console(application_factory=make_application)

@console.command("wait")
async def wait() -> None:
    print("READY", flush=True)
    await anyio.sleep_forever()

console.run()
"""
_SIGNAL_TRAP_SMOKE_SCRIPT = '''
import anyio
import signal
from titanspan.console import CommandFinished, Console
from titanspan.contracts.events import EventDispatcher
from titanspan.contracts.foundation import ServiceProvider
from titanspan.foundation import Application

finished: list[CommandFinished] = []

def make_application(provider: ServiceProvider) -> Application:
    """Build an Application for the signal-trap process test.

    Args:
        provider: Console provider registered for the command process.

    Returns:
        The unstarted application used by this command.
    """
    application = (
        Application.builder().with_service_provider(provider).build()
    )
    dispatcher = application.container.make(EventDispatcher)
    dispatcher.listen(CommandFinished, finished.append)

    def report_shutdown() -> None:
        """Expose the lifecycle result to the parent test.

        The parent uses this message to verify deterministic shutdown.
        """
        status = finished[-1].exit_code if finished else None
        print(f"FINISHED {status}", flush=True)

    application.on_shutdown(report_shutdown)
    return application


console = Console(application_factory=make_application)


@console.command("wait")
async def wait(console: Console) -> None:
    """Finish only after the parent signal reaches the registered trap.

    Args:
        console: Application-owned command host used to register the trap.
    """
    trapped = anyio.Event()

    def record_signal(received_signal: signal.Signals) -> None:
        """Record the signal and let the command finish normally.

        Args:
            received_signal: Signal delivered by the operating system.
        """
        print(f"TRAPPED {received_signal.name}", flush=True)
        trapped.set()

    async def record_termination(received_signal: signal.Signals) -> None:
        """Handle termination asynchronously before normal command exit.

        Args:
            received_signal: Signal delivered by the operating system.
        """
        await anyio.sleep(0)
        record_signal(received_signal)

    console.trap((signal.SIGINT, signal.SIGTERM), record_signal)
    console.trap(signal.SIGTERM, record_termination)
    print("READY", flush=True)
    await trapped.wait()
    print("DONE", flush=True)


console.run()
'''


class _CommandDependency:
    """Represent one service owned by an installed application provider.

    The Console command resolves this service through Foundation's Container.
    """

    def __init__(self, value: str) -> None:
        """Retain the value returned by the provider-owned service.

        Args:
            value: Stable value used by the integration assertion.
        """
        self.value = value

    value: str


class _CommandProvider:
    """Register a service required by an installed Console command.

    Foundation discovers this provider through its public entry-point API.
    """

    def __init__(self, dependency: _CommandDependency) -> None:
        """Retain the instance registered during application composition.

        Args:
            dependency: Shared service instance used by the command.
        """
        self._dependency = dependency

    def register(self, container: ServiceRegistry) -> None:
        """Register the command dependency in the application Container.

        Args:
            container: Canonical registration boundary for this Application.
        """
        container.instance(_CommandDependency, self._dependency)

    _dependency: _CommandDependency


def test_command_resolves_services_from_its_application() -> None:
    """Run an injected command inside one complete application lifecycle.

    The test checks shared service identity and startup cleanup.
    """
    lifecycle: list[str] = []
    resolved_outputs: list[ConsoleOutput] = []
    resolved_configurations: list[ConfigRepository] = []
    active_applications: list[Application] = []
    applications: list[Application] = []
    output = TerminalOutput()

    def make_application(provider: ServiceProvider) -> Application:
        """Build an app with Console services in its canonical Container.

        The command host supplies its output provider before composition.
        """
        application = (
            Application.builder()
            .with_config({"app": {"name": _APPLICATION_NAME}})
            .with_service_provider(provider)
            .on_startup(lambda: lifecycle.append("startup"))
            .on_shutdown(lambda: lifecycle.append("shutdown"))
            .build()
        )
        applications.append(application)
        return application

    console = Console(
        output=output,
        application_factory=make_application,
    )
    registrar: CommandRegistrar = console

    @console.command("inspect")
    def inspect_application(
        label: Annotated[str, Argument()],
        config: ConfigRepository,
        terminal: ConsoleOutput,
    ) -> None:
        """Observe injected services and report one configured value.

        The test compares injected, facade, and helper service access.
        """
        resolved_outputs.append(terminal)
        resolved_configurations.append(Config.repository())
        active_applications.append(app())
        terminal.write(f"{label}: {Config.get('app.name')}")
        assert config.get("app.name") == Config.get("app.name")

    assert callable(registrar.register_command)
    result = ConsoleTester(console).invoke(["inspect", "ready"])

    assert result.exit_code == 0
    assert len(resolved_outputs) == 1
    assert resolved_outputs[0] is output
    assert resolved_configurations == [applications[0].config]
    assert active_applications == applications
    assert active_application_context() is None
    assert lifecycle == ["startup", "shutdown"]


def test_default_factory_loads_application_provider_entry_points(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Resolve installed component services through the default factory.

    The test uses real Foundation provider discovery and Container resolution.
    """
    dependency = _CommandDependency("provider service")
    provider: ServiceProvider = _CommandProvider(dependency)
    entry = SimpleNamespace(
        name="application-services",
        value="application.providers:provider",
        load=lambda: provider,
    )

    def load_entries(*, group: str) -> list[SimpleNamespace]:
        """Return one trusted provider from the framework entry-point group.

        The test replaces only package metadata lookup.
        """
        assert group == "titanspan.providers"
        return [entry]

    monkeypatch.setattr(
        "titanspan.foundation.builder.entry_points",
        load_entries,
    )
    console = Console()

    @console.command("provider")
    def show_provider_service(
        command_dependency: _CommandDependency,
        output: ConsoleOutput,
    ) -> None:
        """Write a value from the installed provider service.

        Args:
            command_dependency: Instance registered during app composition.
            output: Console output resolved from the same application.
        """
        output.write(command_dependency.value)

    result = ConsoleTester(console).invoke(["provider"])

    assert result.exit_code == 0
    assert "provider service" in result.stdout


def test_sync_command_executes_nested_command_in_the_same_application() -> None:
    """Execute a child command through the active sync handler context.

    The nested command must reuse the same Application and lifecycle.
    """
    lifecycle: list[str] = []
    applications: list[object] = []
    child_statuses: list[int] = []

    def make_application(provider: ServiceProvider) -> Application:
        """Build the command application with visible lifecycle callbacks.

        Args:
            provider: Console services and command executor for this host.

        Returns:
            One unstarted command application.
        """
        return (
            Application.builder()
            .with_service_provider(provider)
            .on_startup(lambda: lifecycle.append("startup"))
            .on_shutdown(lambda: lifecycle.append("shutdown"))
            .build()
        )

    console = Console(application_factory=make_application)

    @console.command("child")
    def child(output: ConsoleOutput) -> None:
        """Record the application used by a nested command.

        Args:
            output: Output owned by the invoking Console.
        """
        active = active_application_context()
        assert active is not None
        applications.append(active.application)
        output.write("child command ran")

    @console.command("parent")
    def parent(command_host: Console, output: ConsoleOutput) -> None:
        """Invoke one child through the injected Console host.

        Args:
            command_host: Active command host with the shared catalog.
            output: Output owned by the invoking Console.
        """
        active = active_application_context()
        assert active is not None
        applications.append(active.application)
        status = command_host.execute_sync("child")
        child_statuses.append(status)
        output.write(f"child status: {status}")

    result = ConsoleTester(console).invoke(["parent"])

    assert result.exit_code == 0
    assert "child command ran" in result.stdout
    assert "child status: 0" in result.stdout
    assert len(applications) == _NESTED_COMMAND_COUNT
    assert applications[0] is applications[1]
    assert child_statuses == [0]
    assert lifecycle == ["startup", "shutdown"]


def test_sync_nested_execution_rejects_outside_handler() -> None:
    """Avoid creating an event loop for an invalid sync call site.

    Synchronous nested execution is supported only from Console worker
    handlers, where it can reuse the owning runtime.
    """
    console = Console()

    with pytest.raises(ConsoleRuntimeError):
        console.execute_sync("missing")


@pytest.mark.anyio
async def test_async_nested_command_reuses_the_application() -> None:
    """Await a child command without opening another application lifecycle.

    Async handlers use the existing programmatic execution path directly.
    """
    lifecycle: list[str] = []
    applications: list[object] = []
    child_statuses: list[int] = []

    def make_application(provider: ServiceProvider) -> Application:
        """Build the command application with visible lifecycle callbacks.

        Args:
            provider: Console services and command executor for this host.

        Returns:
            One unstarted command application.
        """
        return (
            Application.builder()
            .with_service_provider(provider)
            .on_startup(lambda: lifecycle.append("startup"))
            .on_shutdown(lambda: lifecycle.append("shutdown"))
            .build()
        )

    console = Console(application_factory=make_application)

    @console.command("child")
    def child(output: ConsoleOutput) -> None:
        """Record the application used by a nested command.

        Args:
            output: Output owned by the invoking Console.
        """
        active = active_application_context()
        assert active is not None
        applications.append(active.application)
        output.write("async child command ran")

    @console.command("parent")
    async def parent(command_host: Console, output: ConsoleOutput) -> None:
        """Await one child through the injected Console host.

        Args:
            command_host: Active command host with the shared catalog.
            output: Output owned by the invoking Console.
        """
        active = active_application_context()
        assert active is not None
        applications.append(active.application)
        status = await command_host.execute_async("child")
        child_statuses.append(status)
        output.write(f"child status: {status}")

    status = await console.execute_async("parent")

    assert status == 0
    assert child_statuses == [0]
    assert len(applications) == _NESTED_COMMAND_COUNT
    assert applications[0] is applications[1]
    assert lifecycle == ["startup", "shutdown"]


def test_silent_sync_nested_command_hides_output_and_preserves_status() -> None:
    """Suppress nested terminal output while preserving explicit status.

    The parent command continues using the normal output service afterward.
    """
    console = Console()

    @console.command("child")
    def child(output: ConsoleOutput) -> None:
        """Write content that a silent call must hide.

        Args:
            output: Output resolved through the active Container.
        """
        output.write("hidden child output")
        output.write_error("hidden child error")
        output.table(["result"], [["hidden table"]])
        with output.progress(1, "hidden progress") as task:
            task.advance()
            task.complete()
        raise ConsoleExitError(_PROGRAMMATIC_EXIT_CODE)

    @console.command("parent")
    def parent(command_host: Console, output: ConsoleOutput) -> None:
        """Invoke the child silently and retain its status.

        Args:
            command_host: Host for nested command execution.
            output: Parent command output, outside the silent scope.
        """
        status = command_host.execute_sync("child", silent=True)
        output.write(f"parent status: {status}")

    result = ConsoleTester(console).invoke(["parent"])

    assert result.exit_code == 0
    assert "parent status: 17" in result.stdout
    assert "hidden" not in result.stdout
    assert "hidden" not in result.stderr


@pytest.mark.anyio
async def test_silent_async_nested_command_hides_failure_output(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Hide nested command output and failures without changing status.

    The async parent remains able to report its own result after the call.
    """
    console = Console()

    @console.command("child")
    def child(output: ConsoleOutput) -> None:
        """Emit data and fail to test silent error handling.

        Args:
            output: Output resolved through the active Container.
        """
        output.write("hidden async child output")
        raise RuntimeError(_COMMAND_FAILURE_SENTINEL)

    @console.command("parent")
    async def parent(command_host: Console, output: ConsoleOutput) -> None:
        """Await the child and report its status through normal output.

        Args:
            command_host: Host for nested command execution.
            output: Parent command output, outside the silent scope.
        """
        status = await command_host.execute_async("child", silent=True)
        output.write(f"async parent status: {status}")

    status = await console.execute_async("parent")
    captured = capsys.readouterr()

    assert status == 0
    assert "async parent status: 1" in captured.out
    assert "hidden async child output" not in captured.out
    assert _COMMAND_FAILURE_SENTINEL not in captured.out
    assert _COMMAND_FAILURE_SENTINEL not in captured.err


@pytest.mark.anyio
async def test_command_lifecycle_events_bracket_nested_execution() -> None:
    """Publish start and finish events around nested command handlers.

    Finish events retain process status and safe exception classification.
    """
    console = Console()
    timeline: list[str] = []
    finished_events: list[CommandFinished] = []

    @console.command("success")
    def success() -> None:
        """Record successful handler execution.

        The test checks handler ordering against lifecycle notifications.
        """
        timeline.append("handler:success")

    @console.command("failure")
    def failure() -> None:
        """Raise one failure for lifecycle status reporting.

        The message contains a sentinel that must not enter event metadata.
        """
        raise RuntimeError(_COMMAND_FAILURE_SENTINEL)

    @console.command("exit")
    def exit_command() -> None:
        """Return a caller-selected process status.

        ConsoleExitError models an intentional nonzero process result.
        """
        raise ConsoleExitError(_LIFECYCLE_EXIT_CODE)

    @console.command("parent")
    async def parent(
        command_host: Console,
        dispatcher: EventDispatcher,
    ) -> None:
        """Register lifecycle listeners and invoke two child commands.

        Args:
            command_host: Host for nested command execution.
            dispatcher: Application-owned event service.
        """

        def record_start(event: CommandStarting) -> None:
            """Add the command start to the observed timeline.

            Args:
                event: Command metadata published by Console.
            """
            timeline.append(f"starting:{event.command_path}")

        def record_finish(event: CommandFinished) -> None:
            """Retain completion metadata without exception text.

            Args:
                event: Command status published by Console.
            """
            finished_events.append(event)
            timeline.append(f"finished:{event.command_path}:{event.exit_code}")

        dispatcher.listen(CommandStarting, record_start)
        dispatcher.listen(CommandFinished, record_finish)

        assert await command_host.execute_async("success") == 0
        assert await command_host.execute_async("failure", silent=True) == 1
        assert await command_host.execute_async("exit") == _LIFECYCLE_EXIT_CODE

    assert await console.execute_async("parent") == 0

    assert timeline == [
        "starting:success",
        "handler:success",
        "finished:success:0",
        "starting:failure",
        "finished:failure:1",
        "starting:exit",
        f"finished:exit:{_LIFECYCLE_EXIT_CODE}",
        "finished:parent:0",
    ]
    failed_event = next(
        event for event in finished_events if event.command_path == "failure"
    )
    assert failed_event.exception_type == "RuntimeError"
    exit_event = next(
        event for event in finished_events if event.command_path == "exit"
    )
    assert exit_event.exception_type is None


@pytest.mark.anyio
async def test_console_starting_event_is_once_before_nested_commands() -> None:
    """Dispatch one Console event before command events per app lifecycle.

    Nested commands reuse the root Application and its one startup event.
    """
    timeline: list[str] = []
    starting_events: list[ConsoleStarting] = []

    def record_console_starting(event: ConsoleStarting) -> None:
        """Retain the host and record its application-level start.

        Args:
            event: Native Console lifecycle metadata.
        """
        starting_events.append(event)
        timeline.append("console-starting")

    def record_command_starting(event: CommandStarting) -> None:
        """Record command order relative to Console startup.

        Args:
            event: Native command lifecycle metadata.
        """
        timeline.append(f"command:{event.command_path}")

    def make_application(provider: ServiceProvider) -> Application:
        """Build the command application and register lifecycle observers.

        Args:
            provider: Console services needed by command execution.

        Returns:
            The application composed for one root command invocation.
        """
        application = (
            Application.builder().with_service_provider(provider).build()
        )
        dispatcher = application.container.make(EventDispatcher)
        dispatcher.listen(ConsoleStarting, record_console_starting)
        dispatcher.listen(CommandStarting, record_command_starting)
        return application

    console = Console(application_factory=make_application)

    @console.command("child")
    def child() -> None:
        """Record one nested command handler invocation.

        The test observes dispatch order through its lifecycle events.
        """
        timeline.append("handler:child")

    @console.command("parent")
    async def parent(command_host: Console) -> None:
        """Execute one child through the active Console and Application.

        Args:
            command_host: Canonical command host shared by the application.
        """
        timeline.append("handler:parent")
        assert await command_host.execute_async("child") == 0

    assert await console.execute_async("parent") == 0

    assert timeline == [
        "console-starting",
        "command:parent",
        "handler:parent",
        "command:child",
        "handler:child",
    ]
    assert len(starting_events) == 1
    assert {"child", "parent"} <= set(starting_events[0].command_names)

    assert await console.execute_async("child") == 0
    assert timeline[-3:] == [
        "console-starting",
        "command:child",
        "handler:child",
    ]
    assert len(starting_events) == _EXPECTED_CONSOLE_START_COUNT


def test_hidden_command_and_alias_use_native_parser() -> None:
    """Run hidden commands and aliases through the production parser.

    Aliases remain callable but stay out of generated help output.
    """
    console = Console()
    calls: list[str] = []

    @console.command("publish", aliases=("release",))
    def publish(revision: Annotated[int, Argument()]) -> None:
        """Record invocation through either public command path.

        The handler is shared by the canonical name and its alias.

        Args:
            revision: Parsed integer identifying the published revision.
        """
        calls.append(f"publish:{revision}")

    @console.command("internal", hidden=True)
    def internal() -> None:
        """Record invocation of a help-hidden command.

        Hidden commands remain available to explicit callers.
        """
        calls.append("internal")

    help_result = ConsoleTester(console).invoke(["--help"])
    canonical_result = ConsoleTester(console).invoke(["publish", "1"])
    alias_result = ConsoleTester(console).invoke(["release", "2"])
    hidden_result = ConsoleTester(console).invoke(["internal"])

    assert help_result.exit_code == 0
    assert "publish" in help_result.stdout
    assert "release" not in help_result.stdout
    assert "internal" not in help_result.stdout
    assert canonical_result.exit_code == 0
    assert alias_result.exit_code == 0
    assert hidden_result.exit_code == 0
    assert calls == ["publish:1", "publish:2", "internal"]
    assert set(console.command_names) == {"publish", "release", "internal"}


@pytest.mark.anyio
async def test_hidden_alias_supports_programmatic_execution() -> None:
    """Execute a hidden alias through the native Python command API.

    Help visibility does not restrict explicit invocation paths.
    """
    console = Console()
    calls: list[str] = []

    @console.command("clear-cache", hidden=True, aliases=("cache:clear",))
    def clear_cache() -> None:
        """Record the registered hidden command handler.

        The alias and primary path resolve to this same function.
        """
        calls.append("clear")

    assert await console.execute_async("cache:clear") == 0
    assert calls == ["clear"]


def test_isolatable_command_executes_cli_controls() -> None:
    """Parse and execute lock controls only on isolatable commands.

    The handler receives no parser-owned keys from the real CLI invocation.
    """
    console = Console()
    calls: list[str] = []

    @console.command("reindex", isolatable=True)
    def reindex() -> None:
        """Record one successful isolated invocation.

        The handler has no framework-owned isolation parameters.
        """
        calls.append("reindex")

    help_result = ConsoleTester(console).invoke(["reindex", "--help"])
    run_result = ConsoleTester(console).invoke(
        [
            "reindex",
            "--isolated",
            "--isolation-exit-code",
            str(_ISOLATION_BUSY_EXIT_CODE),
        ]
    )

    assert run_result.exit_code == 0
    assert calls == ["reindex"]
    assert help_result.exit_code == 0


def test_commands_support_interactive_text_secret_and_choice_prompts() -> None:
    """Collect typed prompt values through the real Console lifecycle.

    Choice input must be validated and secret input must not be echoed.
    """
    console = Console()
    answers: list[tuple[str, str, str]] = []

    @console.command("configure")
    def configure(output: ConsoleOutput) -> None:
        """Collect terminal values before recording configuration.

        Args:
            output: Application-owned interactive Console output service.
        """
        name = output.ask("Name", default="Ada")
        token = output.secret("Token")
        target = output.choice(
            "Target",
            ("local", "production"),
            default="local",
        )
        assert target is not None
        answers.append((name, token, target))

    result = ConsoleTester(console).invoke(
        ["configure"],
        stdin="\nTOKEN-MUST-STAY-HIDDEN\ninvalid\nproduction\n",
    )

    assert result.exit_code == 0
    assert answers == [("Ada", "TOKEN-MUST-STAY-HIDDEN", "production")]
    assert "Name" in result.stdout
    assert "Token" in result.stdout
    assert "Target" in result.stdout
    assert "TOKEN-MUST-STAY-HIDDEN" not in result.stdout + result.stderr


def test_prompt_toolkit_anticipate_accepts_piped_user_input() -> None:
    """Accept free text through Prompt Toolkit's real prompt loop.

    The pipe input verifies suggestions do not constrain command responses.
    """
    terminal_output = StringIO()

    with create_pipe_input() as terminal_input:
        terminal_input.send_text("private-environment\n")
        prompt_output = create_output(
            stdout=terminal_output,
            always_prefer_tty=True,
        )
        with create_app_session(
            input=terminal_input,
            output=prompt_output,
        ):
            answer = TerminalOutput().anticipate(
                "Target",
                ("production", "local"),
            )

    assert answer == "private-environment"


def test_parser_converts_array_arguments_and_repeated_options() -> None:
    """Parse repeated arguments and options into typed lists.

    Typer owns conversion while the handler receives Python-native values.
    """
    console = Console()
    received: list[tuple[list[int], list[str]]] = []

    @console.command("dispatch")
    def dispatch(
        recipients: Annotated[list[int], Argument()],
        *,
        channels: Annotated[list[str], Option("--channel")],
    ) -> None:
        """Record converted repeated CLI values.

        Args:
            recipients: Integer IDs supplied as positional arguments.
            channels: Repeated transport names supplied as options.
        """
        received.append((recipients, channels))

    result = ConsoleTester(console).invoke(
        [
            "dispatch",
            "4",
            "9",
            "--channel",
            "email",
            "--channel",
            "sms",
        ]
    )

    assert result.exit_code == 0
    assert received == [([4, 9], ["email", "sms"])]


def test_parser_rejects_missing_arguments_and_invalid_option_types() -> None:
    """Reject absent required values and failed typed option conversion.

    Parser errors happen before application boot or handler execution.
    """
    calls: list[int] = []
    factory_calls: list[bool] = []

    def application_factory(provider: ServiceProvider) -> Application:
        """Track whether parser validation reaches Foundation setup.

        Args:
            provider: Console output provider for command composition.

        Returns:
            A native Application for the test Console.
        """
        factory_calls.append(True)
        return Application.builder().with_service_provider(provider).build()

    console = Console(application_factory=application_factory)

    @console.command("publish")
    def publish(
        revision: Annotated[int, Argument()],
        *,
        retries: Annotated[int, Option("--retries")] = 0,
    ) -> None:
        """Record valid values only after parser validation succeeds.

        Args:
            revision: Required integer revision number.
            retries: Optional integer retry count.
        """
        calls.append(revision + retries)

    missing = ConsoleTester(console).invoke(["publish"])
    invalid = ConsoleTester(console).invoke(
        ["publish", "5", "--retries", "many"]
    )

    assert missing.exit_code != 0
    assert invalid.exit_code != 0
    assert calls == []
    assert factory_calls == []


@pytest.mark.anyio
async def test_isolation_uses_cache_lock_and_command_key() -> None:
    """Skip same-key work and allow independent keys to proceed.

    Concurrent nested commands share the active application's real Cache.
    """
    console = Console()
    calls: list[str] = []
    statuses: dict[str, list[int]] = {
        "first": [],
        "other": [],
        "busy": [],
    }
    release_first = anyio.Event()
    first_started = anyio.Event()
    other_finished = anyio.Event()

    @console.command(
        "build",
        isolatable=True,
        isolation_ttl=60,
        isolation_key=lambda values: str(values["tenant"]),
        aliases=("build-alias",),
    )
    async def build(tenant: Annotated[str, Argument()]) -> None:
        """Hold one key while recording independent command executions.

        Args:
            tenant: Application-owned workload identifier.
        """
        calls.append(tenant)
        if tenant == "shared" and calls.count("shared") == 1:
            first_started.set()
            await release_first.wait()

    @console.command("coordinate")
    async def coordinate(command_host: Console) -> None:
        """Race one command key against independent and duplicate work.

        Args:
            command_host: Console sharing the active Application context.
        """

        async def run_first() -> None:
            """Hold the shared key until assertions are complete.

            The parent task releases this execution after checking contention.
            """
            statuses["first"].append(
                await command_host.execute_async(
                    "build",
                    {"tenant": "shared"},
                    isolated=True,
                )
            )

        async def run_other() -> None:
            """Run a different key while the first command remains active.

            This task signals when the independent key has completed.
            """
            statuses["other"].append(
                await command_host.execute_async(
                    "build",
                    {"tenant": "other"},
                    isolated=True,
                )
            )
            other_finished.set()

        async with anyio.create_task_group() as task_group:
            task_group.start_soon(run_first)
            await first_started.wait()
            task_group.start_soon(run_other)
            await other_finished.wait()
            statuses["busy"].append(
                await command_host.execute_async(
                    "build",
                    {"tenant": "shared"},
                    isolated=True,
                    isolation_exit_code=_ISOLATION_BUSY_EXIT_CODE,
                )
            )
            statuses["busy"].append(
                await command_host.execute_async(
                    "build-alias",
                    {"tenant": "shared"},
                    isolated=True,
                    isolation_exit_code=_ISOLATION_BUSY_EXIT_CODE,
                )
            )
            release_first.set()

    assert await console.execute_async("coordinate") == 0
    assert statuses == {
        "first": [0],
        "other": [0],
        "busy": [_ISOLATION_BUSY_EXIT_CODE, _ISOLATION_BUSY_EXIT_CODE],
    }
    assert calls == ["shared", "other"]


@pytest.mark.anyio
async def test_isolation_lock_releases_after_handler_failure() -> None:
    """Release an acquired isolation lock when a handler raises.

    A later invocation can acquire the same application-owned key.
    """
    console = Console()
    statuses: list[int] = []
    attempts = 0

    @console.command("migrate", isolatable=True)
    async def migrate() -> None:
        """Fail once so the test can retry under the same lock key.

        The second attempt verifies release on exceptional exit.
        """
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError(_TEMPORARY_COMMAND_FAILURE)

    @console.command("retry")
    async def retry(command_host: Console) -> None:
        """Run two isolated attempts through one active application.

        Args:
            command_host: Console sharing the active Application context.
        """
        statuses.append(
            await command_host.execute_async("migrate", isolated=True)
        )
        statuses.append(
            await command_host.execute_async("migrate", isolated=True)
        )

    assert await console.execute_async("retry") == 0
    assert statuses == [1, 0]
    assert attempts == _EXPECTED_MIGRATION_ATTEMPTS


@pytest.mark.anyio
async def test_isolation_lock_releases_after_cancellation() -> None:
    """Release a Cache lease when an isolated handler is cancelled.

    The same active application can acquire the lock again after cleanup.
    """
    console = Console()
    attempts = 0
    started = anyio.Event()
    statuses: list[int] = []

    @console.command("publish", isolatable=True)
    async def publish() -> None:
        """Hold the first call until its owner cancels the task.

        A later invocation returns normally to prove lease release.
        """
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            started.set()
            await anyio.sleep_forever()

    @console.command("cancel-and-retry")
    async def cancel_and_retry(command_host: Console) -> None:
        """Cancel one active call and retry its key in the same application.

        Args:
            command_host: Console sharing the active Application context.
        """

        async def run_isolated() -> None:
            """Start one call that blocks while holding its Cache lease.

            Cancellation must propagate through Console and release the lock.
            """
            await command_host.execute_async("publish", isolated=True)

        with anyio.CancelScope() as cancel_scope:
            async with anyio.create_task_group() as task_group:
                task_group.start_soon(run_isolated)
                await started.wait()
                cancel_scope.cancel()
        statuses.append(
            await command_host.execute_async("publish", isolated=True)
        )

    assert await console.execute_async("cancel-and-retry") == 0
    assert statuses == [0]
    assert attempts == _EXPECTED_MIGRATION_ATTEMPTS


@pytest.mark.parametrize("ttl", [0, -1, float("inf"), float("nan"), True])
def test_isolation_requires_a_finite_positive_lease(ttl: float) -> None:
    """Reject invalid Cache lease durations during registration.

    The framework does not defer an invalid lock policy until command use.
    """
    with pytest.raises(CommandRegistrationError):
        Console().command(
            "invalid",
            isolatable=True,
            isolation_ttl=ttl,
        )(lambda: None)


def test_isolation_requires_application_and_registered_policy() -> None:
    """Require a Cache-owning app and explicit isolation opt-in.

    Commands without Application composition cannot access the Cache manager.
    """
    with pytest.raises(CommandRegistrationError, match="application-aware"):
        Console().command(
            "bootstrap",
            isolatable=True,
            with_application=False,
        )(lambda: None)
    with pytest.raises(CommandRegistrationError, match="isolatable=True"):
        Console().command(
            "ordinary",
            isolation_key=lambda values: str(values),
        )(lambda: None)


@pytest.mark.anyio
async def test_isolation_validates_programmatic_busy_status() -> None:
    """Reject process statuses outside the supported shell range.

    Invalid programmatic isolation settings fail before app construction.
    """
    console = Console()

    @console.command("sync", isolatable=True)
    def sync_command() -> None:
        """Represent a valid isolatable command for invocation validation.

        The handler must not run for an invalid process status.
        """

    with pytest.raises(CommandInvocationError, match="0 through 255"):
        await console.execute_async(
            "sync",
            isolated=True,
            isolation_exit_code=256,
        )
    with pytest.raises(CommandInvocationError, match="requires isolated"):
        await console.execute_async("sync", isolation_exit_code=12)


def test_isolation_reserves_internal_parser_parameter_names() -> None:
    """Reject handler names that collide with parser-owned lock options.

    The handler must not receive Console's private invocation metadata.
    """
    console = Console()

    def reserved(
        _titanspan_isolated: Annotated[bool, Option("--enabled")] = False,
    ) -> None:
        """Represent a user parameter with a reserved internal name.

        Console must detect this collision before installing parser callbacks.
        """

    with pytest.raises(CommandRegistrationError, match="reserved Console"):
        console.command("collision", isolatable=True)(reserved)


@pytest.mark.anyio
@pytest.mark.parametrize("key", ["", "x" * 1025])
async def test_isolation_rejects_empty_or_oversized_keys(key: str) -> None:
    """Reject custom identities outside the bounded lock-key policy.

    Invalid identities fail before the handler can run.
    """
    console = Console()
    calls: list[str] = []

    @console.command(
        "index",
        isolatable=True,
        isolation_key=lambda values: str(values["key_value"]),
    )
    async def index(key_value: Annotated[str, Argument()]) -> None:
        """Record valid invocations after the identity is checked.

        Args:
            key_value: Parsed key submitted to the handler.
        """
        calls.append(key_value)

    status = await console.execute_async(
        "index",
        {"key_value": key},
        isolated=True,
    )

    assert status == 1
    assert calls == []


def test_default_factory_uses_conventional_application_bootstrap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Execute commands through the application's canonical factory.

    The fixed bootstrap convention keeps Console and HTTP composition aligned.
    """
    app_source = '''"""Build the Console integration application."""

from pathlib import Path

from titanspan import Application
from titanspan.contracts import ServiceProvider

from .settings import APPLICATION_NAME


def create_application(
    *additional_providers: ServiceProvider,
) -> Application:
    """Build one application with trusted providers and test settings.

    Args:
        *additional_providers: Host providers registered by Console.

    Returns:
        One unstarted application owned by Foundation.
    """
    builder = (
        Application.builder()
        .with_base_path(Path(__file__).resolve().parents[1])
        .with_config({"app": {"name": APPLICATION_NAME}})
        .discover_providers()
    )
    for provider in additional_providers:
        builder.with_service_provider(provider)
    return builder.build()
'''
    applications: list[Application] = []
    for application_name in ("console-first", "console-second"):
        application_root = tmp_path / application_name
        bootstrap = application_root / "bootstrap"
        bootstrap.mkdir(parents=True)
        (bootstrap / "settings.py").write_text(
            f'"""Define settings for {application_name}."""\n'
            f'APPLICATION_NAME: str = "{application_name}"\n',
            encoding="utf-8",
        )
        (bootstrap / "app.py").write_text(
            app_source,
            encoding="utf-8",
        )
        monkeypatch.chdir(application_root)
        console = Console()

        @console.command("inspect")
        def inspect_application(
            config: ConfigRepository,
            output: ConsoleOutput,
        ) -> None:
            """Write the application name selected by its bootstrap.

            Args:
                config: Configuration composed by the selected factory.
                output: Output service registered in that same application.
            """
            active = active_application_context()
            assert active is not None
            assert isinstance(active.application, Application)
            applications.append(active.application)
            output.write(str(config.get("app.name")))

        result = ConsoleTester(console).invoke(["inspect"])
        cached_console = Console()
        cached_console.command("inspect")(inspect_application)
        cached_result = ConsoleTester(cached_console).invoke(["inspect"])

        assert result.exit_code == 0
        assert application_name in result.stdout
        assert cached_result.exit_code == 0
        assert application_name in cached_result.stdout
        assert applications[0] is not applications[1]
        assert active_application_context() is None


@pytest.mark.parametrize(
    ("application_source", "expected_message"),
    [
        (
            '"""Omit the required factory export."""\n'
            'APPLICATION_NAME: str = "invalid"\n',
            "must define a callable create_application",
        ),
        (
            '"""Fail while loading the trusted bootstrap."""\n'
            'raise RuntimeError("bootstrap failed")\n',
            "The application bootstrap could not be loaded",
        ),
        (
            '"""Return an invalid application value."""\n'
            "from titanspan.contracts import ServiceProvider\n\n"
            "def create_application(\n"
            "    *additional_providers: ServiceProvider,\n"
            ") -> object:\n"
            '    """Return a value that Foundation cannot run."""\n'
            "    return object()\n",
            "must return a native Application",
        ),
    ],
)
def test_default_factory_rejects_invalid_application_bootstraps(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    application_source: str,
    expected_message: str,
) -> None:
    """Fail safely when the selected application bootstrap is invalid.

    Args:
        tmp_path: Isolated application root for one failure case.
        monkeypatch: Restores process working-directory state.
        application_source: Source loaded from the fixed bootstrap path.
        expected_message: Safe framework-owned failure description.
    """
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "app.py").write_text(
        application_source,
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    console = Console(show_exception_details=True)

    @console.command("inspect")
    def inspect_application(output: ConsoleOutput) -> None:
        """Run after bootstrap validation succeeds.

        Args:
            output: Console output owned by the command application.
        """
        output.write("inspected")

    result = ConsoleTester(console).invoke(["inspect"])

    assert result.exit_code == 1
    assert expected_message in " ".join(result.stderr.split())


def test_default_factory_rejects_bootstrap_symlinks_outside_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject a conventional bootstrap file that escapes its root.

    The Console must not execute a file reached through an external symlink.
    """
    external_file = tmp_path / "external_app.py"
    external_file.write_text(
        '"""A bootstrap outside the selected application root."""\n'
        'raise RuntimeError("outside bootstrap executed")\n',
        encoding="utf-8",
    )
    application_root = tmp_path / "application"
    bootstrap = application_root / "bootstrap"
    bootstrap.mkdir(parents=True)
    (bootstrap / "app.py").symlink_to(external_file)
    monkeypatch.chdir(application_root)
    console = Console()

    @console.command("inspect")
    def inspect_application(output: ConsoleOutput) -> None:
        """Run only when no invalid bootstrap file exists.

        Args:
            output: Console output owned by the command application.
        """
        output.write("inspected")

    result = ConsoleTester(console).invoke(["inspect"])

    assert result.exit_code == 1
    assert "ConsoleRuntimeError" in result.stderr
    assert "outside bootstrap executed" not in result.stderr


@pytest.mark.anyio
async def test_async_execution_reuses_the_active_application() -> None:
    """Execute a registered command without bootstrapping another graph.

    The command runs inside the existing app and resolves its current services.
    """
    dependency = _CommandDependency("active application")
    output = TerminalOutput()
    application = (
        Application.builder()
        .with_service_provider(ConsoleServiceProvider(output))
        .with_service_provider(_CommandProvider(dependency))
        .build()
    )
    factory_calls: list[bool] = []
    observations: list[
        tuple[int, _CommandDependency, ConsoleOutput, Application]
    ] = []

    def unexpected_application_factory(
        provider: ServiceProvider,
    ) -> Application:
        """Fail if active execution builds an unrelated application.

        Args:
            provider: Console service provider that should not be installed.

        Raises:
            AssertionError: If active execution requests a new application.
        """
        del provider
        factory_calls.append(True)
        message = _UNEXPECTED_FACTORY_MESSAGE
        raise AssertionError(message)

    console = Console(
        output=output,
        application_factory=unexpected_application_factory,
    )
    commands = console.add_group("maintenance")

    @commands.command("inspect")
    def inspect(
        value: Annotated[int, Argument()],
        command_dependency: _CommandDependency,
        command_output: ConsoleOutput,
    ) -> None:
        """Record values and the active app from a sync command.

        Args:
            value: Explicitly supplied command input.
            command_dependency: Application-owned dependency.
            command_output: Output registered in the active application.
        """
        observations.append(
            (value, command_dependency, command_output, app()),
        )

    async with application:
        status = await console.execute_async(
            "maintenance inspect",
            {"value": 17},
        )

    assert status == 0
    assert observations == [(17, dependency, output, application)]
    assert factory_calls == []


@pytest.mark.anyio
async def test_async_execution_owns_standalone_lifecycle_and_exit_status() -> (
    None
):
    """Use Foundation startup and shutdown outside the CLI entry point.

    An explicit command exit status remains available to async callers.
    """
    lifecycle: list[str] = []
    invoked_output: list[ConsoleOutput] = []
    output = TerminalOutput()

    def make_application(provider: ServiceProvider) -> Application:
        """Build an application with Console output and lifecycle hooks.

        Args:
            provider: Output provider owned by this Console instance.

        Returns:
            Application used for one programmatic command execution.
        """
        return (
            Application.builder()
            .with_service_provider(provider)
            .on_startup(lambda: lifecycle.append("startup"))
            .on_shutdown(lambda: lifecycle.append("shutdown"))
            .build()
        )

    console = Console(
        output=output,
        application_factory=make_application,
    )

    @console.command("stop", with_application=True)
    async def stop(command_output: ConsoleOutput) -> None:
        """Request one process status from an async command handler.

        Args:
            command_output: Output service from the Console provider.
        """
        invoked_output.append(command_output)
        raise ConsoleExitError(_PROGRAMMATIC_EXIT_CODE)

    status = await console.execute_async("stop")

    assert status == _PROGRAMMATIC_EXIT_CODE
    assert invoked_output == [console.output]
    assert invoked_output[0] is console.output
    assert lifecycle == ["startup", "shutdown"]


@pytest.mark.anyio
async def test_integer_command_results_set_process_status() -> None:
    """Use integer handler results as process status codes.

    The CLI parser, Python invocation, and finished event must agree.
    """
    events: list[CommandFinished] = []

    def make_application(provider: ServiceProvider) -> Application:
        """Build one app and retain its command lifecycle events.

        Args:
            provider: Console provider registered before composition.

        Returns:
            Application whose event dispatcher observes the handlers.
        """
        application = (
            Application.builder().with_service_provider(provider).build()
        )
        application.container.make(EventDispatcher).listen(
            CommandFinished,
            events.append,
        )
        return application

    console = Console(application_factory=make_application)

    @console.command("integer-cli")
    def integer_cli() -> int:
        """Return one non-zero CLI status.

        The parser must expose the returned process status.
        """
        return _PROGRAMMATIC_EXIT_CODE

    @console.command("integer-python")
    async def integer_python() -> int:
        """Return one distinct async invocation status.

        The Python API must return the handler's process status.
        """
        return _INTERRUPT_EXIT_CODE

    cli_result = await anyio.to_thread.run_sync(
        ConsoleTester(console).invoke,
        ["integer-cli"],
    )
    programmatic_status = await console.execute_async("integer-python")

    assert cli_result.exit_code == _PROGRAMMATIC_EXIT_CODE
    assert programmatic_status == _INTERRUPT_EXIT_CODE
    assert events == [
        CommandFinished("integer-cli", _PROGRAMMATIC_EXIT_CODE),
        CommandFinished("integer-python", _INTERRUPT_EXIT_CODE),
    ]


@pytest.mark.anyio
async def test_integer_handler_result_rejects_out_of_range_status() -> None:
    """Turn an invalid integer command status into a safe failure.

    The lifecycle event records the rejected result without leaking it.
    """
    events: list[CommandFinished] = []

    def make_application(provider: ServiceProvider) -> Application:
        """Build an app that observes one command completion.

        Args:
            provider: Console provider registered before composition.

        Returns:
            Application whose event dispatcher records command completion.
        """
        application = (
            Application.builder().with_service_provider(provider).build()
        )
        application.container.make(EventDispatcher).listen(
            CommandFinished,
            events.append,
        )
        return application

    console = Console(application_factory=make_application)

    @console.command("invalid-status")
    def invalid_status() -> int:
        """Return a status beyond the supported process range.

        Console must report invalid return values as command failures.
        """
        return 256

    status = await console.execute_async("invalid-status")

    assert status == 1
    assert events == [
        CommandFinished(
            "invalid-status",
            1,
            "CommandInvocationError",
        )
    ]


@pytest.mark.anyio
async def test_async_execution_rejects_unknown_and_missing_values() -> None:
    """Reject invalid programmatic input before application startup.

    Python callers must provide every required declared command value.
    """
    console = Console()

    @console.command("inspect", with_application=False)
    def inspect(label: Annotated[str, Argument()]) -> None:
        """Accept one declared value for validation of invocation metadata.

        Args:
            label: Required command input.
        """
        del label

    with pytest.raises(CommandInvocationError):
        await console.execute_async("missing")
    with pytest.raises(CommandInvocationError):
        await console.execute_async("inspect")
    with pytest.raises(CommandInvocationError):
        await console.execute_async("inspect", {"other": "value"})


@pytest.mark.anyio
async def test_async_execution_reports_safe_failure_status(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Return status one without printing arbitrary exception text.

    Foundation reports the failure while Console keeps its terminal message
    limited to the command path and exception type.
    """
    console = Console()

    @console.command("fail")
    async def fail() -> None:
        """Raise an error containing a synthetic sensitive marker.

        The command output must not include the exception message.
        """
        raise RuntimeError(_COMMAND_FAILURE_SENTINEL)

    status = await console.execute_async("fail")
    terminal = capsys.readouterr()

    assert status == 1
    assert "RuntimeError" in terminal.err
    assert _COMMAND_FAILURE_SENTINEL not in terminal.err


@pytest.mark.anyio
async def test_async_execution_rejects_an_invalid_active_app_context() -> None:
    """Reject an active context that does not own its Container.

    Programmatic execution must not silently create a second service graph.
    """
    application = Application()
    other_application = Application()
    console = Console()

    @console.command("noop")
    async def noop() -> None:
        """Provide a command that cannot run in an invalid context.

        The test asserts that Console rejects the active app first.
        """
        pytest.fail("The invalid active context reached the command.")

    with (
        bind_application_context(application, other_application.container),
        pytest.raises(ConsoleRuntimeError, match="invalid active"),
    ):
        await console.execute_async("noop")


@pytest.mark.anyio
async def test_async_execution_cancellation_shuts_down_owned_application() -> (
    None
):
    """Propagate cancellation after the command application cleans up.

    The command remains application-owned until its async handler exits.
    """
    lifecycle: list[str] = []
    started = anyio.Event()
    finished_events: list[CommandFinished] = []

    def make_application(provider: ServiceProvider) -> Application:
        """Create an application whose cleanup is visible to the test.

        Args:
            provider: Console output service for the command execution.

        Returns:
            A fresh application with startup and shutdown callbacks.
        """
        application = (
            Application.builder()
            .with_service_provider(provider)
            .on_startup(lambda: lifecycle.append("startup"))
            .on_shutdown(lambda: lifecycle.append("shutdown"))
            .build()
        )
        dispatcher = application.container.make(EventDispatcher)

        def record_finished(event: CommandFinished) -> None:
            """Retain the cancellation status published by Console.

            Args:
                event: Completed command metadata.
            """
            finished_events.append(event)

        dispatcher.listen(CommandFinished, record_finished)
        return application

    console = Console(application_factory=make_application)

    @console.command("wait")
    async def wait_for_cancellation() -> None:
        """Wait until the command receives cancellation.

        The test uses an event to signal command startup.
        """
        started.set()
        await anyio.sleep_forever()

    async def invoke() -> None:
        """Run one command inside the task group.

        Cancellation must pass through the Console API.
        """
        _ = await console.execute_async("wait")

    with anyio.CancelScope() as cancellation:
        async with anyio.create_task_group() as task_group:
            task_group.start_soon(invoke)
            await started.wait()
            cancellation.cancel()

    assert cancellation.cancel_called
    assert lifecycle == ["startup", "shutdown"]
    assert len(finished_events) == 1
    assert finished_events[0].exit_code is None
    assert (
        finished_events[0].exception_type
        == anyio.get_cancelled_exc_class().__name__
    )


def test_keyboard_interrupt_reports_shell_status_and_cleans_application() -> (
    None
):
    """Map a CLI keyboard interrupt to the standard shell status.

    The command finish event and application shutdown must both complete.
    """
    lifecycle: list[str] = []
    finished_events: list[CommandFinished] = []

    def make_application(provider: ServiceProvider) -> Application:
        """Create one app and register a lifecycle observer.

        Args:
            provider: Console output provider for command execution.

        Returns:
            The isolated Application used by Console.
        """
        application = (
            Application.builder()
            .with_service_provider(provider)
            .on_startup(lambda: lifecycle.append("startup"))
            .on_shutdown(lambda: lifecycle.append("shutdown"))
            .build()
        )
        dispatcher = application.container.make(EventDispatcher)

        def record_finished(event: CommandFinished) -> None:
            """Retain the process outcome without exception text.

            Args:
                event: Completed command metadata.
            """
            finished_events.append(event)

        dispatcher.listen(CommandFinished, record_finished)
        return application

    console = Console(application_factory=make_application)

    @console.command("interrupt")
    def interrupt() -> None:
        """Simulate the interrupt delivered by a terminal signal.

        Click should convert KeyboardInterrupt into shell status 130.
        """
        raise KeyboardInterrupt

    result = console.invoke(["interrupt"])

    assert result.exit_code == _INTERRUPT_EXIT_CODE
    assert lifecycle == ["startup", "shutdown"]
    assert len(finished_events) == 1
    assert finished_events[0].exit_code == _INTERRUPT_EXIT_CODE
    assert finished_events[0].exception_type == "KeyboardInterrupt"


def test_cli_signal_receiver_cancels_a_started_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise signal cancellation through the live Application lifecycle.

    The separate subprocess test verifies operating-system signal delivery.
    """
    command_started = ThreadEvent()
    finished_events: list[CommandFinished] = []

    @contextmanager
    def receive_one_signal(
        *_signals: signal.Signals,
    ) -> Generator[AsyncIterator[signal.Signals], None, None]:
        """Yield SIGTERM after the command begins in the application.

        Args:
            _signals: Signal choices requested by the CLI signal boundary.

        Yields:
            An async receiver that emits one deterministic termination.
        """

        async def signals() -> AsyncIterator[signal.Signals]:
            """Wait for command startup before emitting SIGTERM.

            The thread event coordinates the async command with this receiver.
            """
            started = await anyio.to_thread.run_sync(
                command_started.wait,
                _PROCESS_READY_TIMEOUT_SECONDS,
            )
            if not started:
                raise RuntimeError(_SIGNAL_TEST_START_TIMEOUT_ERROR)
            yield signal.SIGTERM

        yield signals()

    monkeypatch.setattr(anyio, "open_signal_receiver", receive_one_signal)

    def make_application(provider: ServiceProvider) -> Application:
        """Build the real command Application and observe completion.

        Args:
            provider: Console services registered before composition.

        Returns:
            An Application whose event dispatcher records command status.
        """
        application = (
            Application.builder().with_service_provider(provider).build()
        )
        application.container.make(EventDispatcher).listen(
            CommandFinished,
            finished_events.append,
        )
        return application

    console = Console(application_factory=make_application)

    @console.command("wait")
    async def wait() -> None:
        """Stay active until the receiver delivers termination.

        The command uses the actual application lifecycle.
        """
        command_started.set()
        await anyio.sleep_forever()

    result = console.invoke(["wait"])

    assert result.exit_code == _SIGTERM_EXIT_CODE
    assert len(finished_events) == 1
    assert finished_events[0].exit_code == _SIGTERM_EXIT_CODE


def test_cli_signal_traps_run_sync_and_async_callbacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run registered signal callbacks without cancelling the command.

    The in-process receiver exercises trap registration and callback dispatch
    under pytest coverage while Console uses its normal Application lifecycle.
    """
    traps_registered = ThreadEvent()
    handled_signals: list[str] = []

    @contextmanager
    def receive_trapped_signals(
        *_signals: signal.Signals,
    ) -> Generator[AsyncIterator[signal.Signals], None, None]:
        """Yield two signals after the command has registered both callbacks.

        Args:
            _signals: Signal choices requested by the CLI signal boundary.

        Yields:
            An async receiver that emits the two trapped signals.
        """

        async def signals() -> AsyncIterator[signal.Signals]:
            """Wait for trap registration before emitting signals.

            The parent receiver waits until both callbacks are available.
            """
            started = await anyio.to_thread.run_sync(
                traps_registered.wait,
                _PROCESS_READY_TIMEOUT_SECONDS,
            )
            if not started:
                raise RuntimeError(_SIGNAL_TEST_START_TIMEOUT_ERROR)
            yield signal.SIGTERM
            yield signal.SIGINT

        yield signals()

    monkeypatch.setattr(anyio, "open_signal_receiver", receive_trapped_signals)
    console = Console()

    @console.command("wait")
    async def wait(console: Console) -> None:
        """Wait until both signal callbacks finish.

        Args:
            console: Application-owned Console service used for registration.
        """
        callbacks_finished = anyio.Event()

        def handle_termination(received_signal: signal.Signals) -> None:
            """Record SIGTERM without interrupting the active command.

            Args:
                received_signal: Signal delivered by the process receiver.
            """
            handled_signals.append(received_signal.name)
            if len(handled_signals) == _EXPECTED_TRAPPED_SIGNAL_COUNT:
                callbacks_finished.set()

        async def handle_interrupt(received_signal: signal.Signals) -> None:
            """Record SIGINT through the asynchronous callback path.

            Args:
                received_signal: Signal delivered by the process receiver.
            """
            await anyio.lowlevel.checkpoint()
            handled_signals.append(received_signal.name)
            if len(handled_signals) == _EXPECTED_TRAPPED_SIGNAL_COUNT:
                callbacks_finished.set()

        console.trap(signal.SIGTERM, handle_termination)
        console.trap(signal.SIGINT, handle_interrupt)
        traps_registered.set()
        await callbacks_finished.wait()

    result = console.invoke(["wait"])

    assert result.exit_code == 0
    assert handled_signals == ["SIGTERM", "SIGINT"]


@pytest.mark.parametrize(
    ("received_signal", "expected_exit_code"),
    [
        (signal.SIGINT, _INTERRUPT_EXIT_CODE),
        (signal.SIGTERM, _SIGTERM_EXIT_CODE),
    ],
)
@pytest.mark.skipif(sys.platform == "win32", reason="AnyIO signals need POSIX")
def test_cli_signal_cancels_command_and_shuts_down_application(
    received_signal: signal.Signals,
    expected_exit_code: int,
    tmp_path: Path,
) -> None:
    """Cancel a live CLI command and finish its application lifecycle.

    The subprocess exercises operating-system signal delivery and cleanup.
    """
    environment = os.environ.copy()
    source_path = Path(__file__).parents[3] / "src"
    environment["PYTHONPATH"] = str(source_path)
    # The executable, script, and command arguments are fixed by this test.
    process = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", _SIGTERM_SMOKE_SCRIPT, "wait"],
        cwd=tmp_path,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdout is not None

    try:
        readable, _, _ = select.select(
            [process.stdout],
            [],
            [],
            _PROCESS_READY_TIMEOUT_SECONDS,
        )
        assert readable, "CLI command did not signal readiness."
        assert process.stdout.readline().strip() == "READY"
        process.send_signal(received_signal)
        stdout, stderr = process.communicate(
            timeout=_PROCESS_SHUTDOWN_TIMEOUT_SECONDS,
        )
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=_PROCESS_SHUTDOWN_TIMEOUT_SECONDS)

    assert process.returncode == expected_exit_code, stderr
    assert f"FINISHED {expected_exit_code}" in stdout


@pytest.mark.parametrize(
    ("received_signal", "expected_signal_name"),
    [(signal.SIGINT, "SIGINT"), (signal.SIGTERM, "SIGTERM")],
)
@pytest.mark.skipif(sys.platform == "win32", reason="AnyIO signals need POSIX")
def test_cli_signal_trap_runs_callback_and_finishes_normally(
    received_signal: signal.Signals,
    expected_signal_name: str,
    tmp_path: Path,
) -> None:
    """Run a trapped signal callback without cancelling its command.

    The child process exercises signal delivery, dependency injection, and
    Application shutdown through the installed Console runtime.

    Args:
        received_signal: Signal delivered by the parent process.
        expected_signal_name: Name recorded by the signal callback.
        tmp_path: Isolated working directory for the child process.
    """
    environment = os.environ.copy()
    source_path = Path(__file__).parents[3] / "src"
    environment["PYTHONPATH"] = str(source_path)
    process = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", _SIGNAL_TRAP_SMOKE_SCRIPT, "wait"],
        cwd=tmp_path,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdout is not None

    try:
        readable, _, _ = select.select(
            [process.stdout],
            [],
            [],
            _PROCESS_READY_TIMEOUT_SECONDS,
        )
        assert readable, "Signal-trap command did not become ready."
        assert process.stdout.readline().strip() == "READY"
        process.send_signal(received_signal)
        stdout, stderr = process.communicate(
            timeout=_PROCESS_SHUTDOWN_TIMEOUT_SECONDS,
        )
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=_PROCESS_SHUTDOWN_TIMEOUT_SECONDS)

    assert process.returncode == 0, stderr
    assert f"TRAPPED {expected_signal_name}" in stdout
    assert "DONE" in stdout
    assert "FINISHED 0" in stdout


@pytest.mark.anyio
async def test_programmatic_execution_rejects_signal_traps() -> None:
    """Require process-owned signal handling for command traps.

    The programmatic execution API leaves process cancellation to its caller.
    """
    console = Console()

    @console.command("trap")
    async def register_trap(console: Console) -> None:
        """Attempt registration outside the CLI process boundary.

        Args:
            console: Application-owned Console service.
        """
        console.trap(signal.SIGTERM, lambda _: None)

    with pytest.raises(ConsoleRuntimeError, match="only during CLI"):
        await console.execute_async("trap")


@pytest.mark.parametrize("signals", [(), (signal.SIGABRT,)])
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="CLI signal traps need POSIX",
)
def test_cli_signal_trap_rejects_invalid_signal_configuration(
    signals: tuple[signal.Signals, ...],
) -> None:
    """Reject empty and unsupported signal configuration.

    Args:
        signals: Invalid signal configuration passed to the command.
    """
    console = Console()
    errors: list[str] = []

    @console.command("trap")
    def register_trap(console: Console) -> None:
        """Attempt an empty signal registration.

        Args:
            console: Application-owned Console service.
        """
        try:
            console.trap(signals, lambda _: None)
        except ConsoleRuntimeError as error:
            errors.append(str(error))

    result = ConsoleTester(console).invoke(["trap"])

    assert result.exit_code == 0
    assert len(errors) == 1
    assert "Signal traps support" in errors[0]
