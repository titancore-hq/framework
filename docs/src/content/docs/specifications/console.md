---
title: "Console behavioral specification"
---

# Console behavioral specification

This specification records verified behavior in `titanspan.console`. Typer
owns command parsing. Rich owns terminal rendering. Foundation owns
application composition and resource cleanup.

## Capability inventory

| Capability | Status | Evidence |
| --- | --- | --- |
| Native command registration | Implemented | `tests/unit/console/`; shared `CommandRegistrar` contract |
| Decorator registration | Implemented | Handler identity and invocation tests |
| Nested command groups | Implemented | Real Typer invocation tests |
| Typed arguments and options | Implemented | `Annotated` metadata and default-value tests |
| Repeated inputs and parser validation | Implemented | `test_parser_converts_array_arguments_and_repeated_options` and `test_parser_rejects_missing_arguments_and_invalid_option_types` |
| Function and class handlers | Implemented | Sync function and async class command tests |
| Callable object handlers | Implemented | Bound `__call__` signature and injection test |
| Laravel 13.x bounded choice retries | Implemented | `ConsoleOutput.choice(..., attempts=...)`; valid response and exhaustion tests in `tests/unit/console/test_console.py` |
| Container injection | Implemented | Unit and Foundation integration tests; installed-wheel smoke invokes an injected command and captures its application logger |
| Application startup and shutdown | Implemented | Lifecycle callbacks run around each command |
| Trusted installed command discovery | Implemented | Deterministic entry-point loading tests |
| Installed application provider discovery | Implemented | Default factory uses Foundation provider discovery |
| Canonical application factory selection | Implemented | `test_default_factory_uses_conventional_application_bootstrap` |
| Conventional application commands | Implemented | `routes/console.py` handlers exposed through trusted `titanspan.commands` entry points |
| Terminal text, tables, confirmations, text/secret/single-choice/multiple-choice/suggested prompts, and progress | Implemented | Real parser and Foundation integration in `test_commands_support_interactive_text_secret_and_choice_prompts`; Prompt Toolkit input and completion tests, checkbox selection, Rich adapter, and silent delegation tests in `tests/unit/console/test_console.py` and `tests/integration/console/test_console_lifecycle.py` |
| Process status and error reporting | Implemented | `ConsoleExitError` and validated integer handler results; `test_integer_command_results_set_process_status` and `test_integer_handler_result_rejects_out_of_range_status` |
| Process signal handling | Implemented for POSIX CLI entry points on the main thread | `test_cli_signal_cancels_command_and_shuts_down_application` verifies SIGINT/SIGTERM statuses and shutdown; `test_keyboard_interrupt_reports_shell_status_and_cleans_application` covers direct interrupts |
| Async programmatic execution | Implemented | Active app reuse, standalone lifecycle, input checks, and cancellation tests |
| Nested command execution | Implemented | `test_sync_command_executes_nested_command_in_the_same_application` and `test_async_nested_command_reuses_the_application` |
| Silent nested execution | Implemented | `test_silent_sync_nested_command_hides_output_and_preserves_status` and `test_silent_async_nested_command_hides_failure_output` |
| Console startup and command lifecycle events | Implemented for application-aware commands | `test_console_starting_event_precedes_root_and_nested_commands` and `test_command_lifecycle_events_bracket_nested_execution`; standalone commands do not initialize application events |
| Hidden commands and aliases | Implemented | Production parser and programmatic invocation tests in `tests/integration/console/test_console_lifecycle.py` |
| Cache-backed isolatable commands | Implemented | Real Cache lock contention, independent keys, failure cleanup, and parser option tests in `tests/integration/console/test_console_lifecycle.py` |
| Parser-backed command tests | Implemented | `ConsoleTester` delegates to the production parser |
| Configuration commands | Implemented | `tests/unit/config/test_config_cli.py` |
| Framework information command | Implemented | `about` reports Titanspan and Python versions without starting an application |
| Route inspection commands | Implemented | `route:list`, `route:cache`, and `route:clear` use active application services |
| Event inspection commands | Implemented | `event:list`, `event:cache`, and `event:clear` use the Events discovery API and application configuration |
| Runtime HTTP maintenance commands | Implemented | `down` and `up` resolve `MaintenanceState` from the canonical Application Container; retry, refresh, redirect, status, signed bypass, and live `up` behavior are covered by `tests/integration/console/test_maintenance_commands.py` and installed-wheel smoke |
| Artifact generation | Implemented | Seven generators write typed files under `ApplicationPaths`; middleware targets `app/http/middleware/` and `test_generated_middleware_imports_and_runs_in_route_dispatch` imports and dispatches the generated class |
| Full application scaffolding | Deferred | No complete generated application template is maintained |

## Public API

| API | Behavior |
| --- | --- |
| `Console(...)` | Create one command registry and parser adapter |
| `Console(show_exception_details=False)` | Show only command and exception class unless detailed diagnostics are enabled |
| `command(name, hidden=False, aliases=(), isolatable=False, ...)` | Register a handler, optionally hide it from help, add hidden aliases, or opt into Cache lock isolation |
| `register_command(name, handler, hidden=False, aliases=(), isolatable=False, ...)` | Register a function or command class and optional hidden aliases or Cache lock isolation |
| `add_group(name, ...)` | Create a nested registry sharing command-path state |
| `discover_commands(group=...)` | Load trusted installed entry points once |
| `run()` | Parse process arguments and execute one command |
| `invoke(arguments, stdin=...)` | Run the real parser with captured streams |
| `execute_async(command_path, values=None, silent=False, isolated=False, isolation_exit_code=0)` | Run a registered command from Python; silent calls suppress output and retain status |
| `execute_sync(command_path, values=None, silent=False, isolated=False, isolation_exit_code=0)` | Run a nested command from a synchronous handler in the current Application |
| `ConsoleStarting` | Carry the sorted command catalog before the first command event in an application-aware root execution |
| `output` | Return the configured `ConsoleOutput` implementation |
| `ConsoleOutput.ask()`, `secret()`, `choice()`, `choices()`, `anticipate()` | Read text, hidden input, retried or bounded single choice, several checkbox selections, and free text with input-dependent suggestions |
| `command_names` | Return registered command paths in sorted order |
| `Argument(...)`, `Option(...)` | Mark typed parameters as CLI values |
| `TerminalOutput` | Implement text, table, prompt, and progress output |
| `ConsoleTester` | Provide a native test helper around `Console.invoke()` |

Unmarked handler parameters resolve through the canonical application
Container. Explicit CLI values take precedence over injected values. Required
primitive parameters must use `Argument` or `Option` metadata.

## Application ownership

Each CLI application-aware command creates a fresh Application through its
configured factory. The factory receives `ConsoleServiceProvider`, which
registers the selected output instance through the shared `ServiceRegistry`
contract before Container composition. The default factory loads the fixed
`bootstrap/app.py:create_application` convention when present and passes the
Console provider to it. Otherwise, it builds from the current directory and
discovers trusted `titanspan.providers` entry points through Foundation.
`execute_async()` reuses an active Application. `execute_sync()` bridges from
a synchronous handler's AnyIO worker thread to the same runtime; it does not
create a nested event loop. Async handlers should await `execute_async()`.
Passing `silent=True` suppresses `ConsoleOutput` messages, errors, tables,
and progress while preserving the command status. Prompts remain interactive
so silent calls do not guess answers. `choices()` returns `None` on cancellation.
Without an active context, `execute_async()`
creates and closes one Application through the same factory.

Foundation starts the Application, activates its context, runs provider boot
and invokes the handler through the Container. Foundation then shuts down the
Application on success, command exit, failure, or cancellation. The command
does not keep an Application singleton between invocations.

Bootstrap commands may set `with_application=False`. These commands run
without Container injection or Foundation lifecycle ownership. They must use
only explicit CLI values and services that are safe before application
construction.

Unexpected command failures return status 1. Terminal output shows the
command path and exception class by default. `show_exception_details=True`
prints bounded exception chains and traceback text. Detailed output can
contain secrets.

## Command parameters

CLI parameters use `typing.Annotated` with `Argument` or `Option`. Their Python
parameter defaults remain the parser defaults. Other parameters use Container
injection. Positional-only and variadic parameters fail during registration.
Unresolved dependencies fail through the Container's native error behavior.

Command classes expose a callable `handle()` method. The Container resolves
the command class and its constructor dependencies for every invocation. The
bound `handle()` method then receives parsed CLI values and injected services.
Callable instances expose their bound `__call__` signature for parsing and
Container injection.

## Discovery and registration

`discover_commands()` reads Python entry points from one named group. The
installed `titanspan` entry point discovers commands before parsing. The
conventional `routes/console.py` module can provide handlers through the
application package's `titanspan.commands` entry points. Command discovery
sorts entries by name and value, records successful loads, and skips them on
repeated calls. The default Application factory uses the fixed
`bootstrap/app.py:create_application` convention when present; otherwise it
discovers service providers from `titanspan.providers`. Entry-point discovery
imports installed package code and therefore accepts only trusted
distributions. The bootstrap imports only that fixed application file and
isolates relative imports by resolved application root.
The built-in configuration commands accept `--path` to select an application
root. They default to the current directory and never call `chdir()`.
Route metadata commands use `ApplicationPaths` and write under the active
application's `bootstrap/cache` directory. The snapshot does not change route
discovery or startup compilation.

Artifact generators also use `ApplicationPaths`. They accept a class name or
dotted application module path, create missing parent directories, reject
resolved destinations outside the root, and open files exclusively. Existing
files remain unchanged. The listener generator requires a trusted dotted event
class path. Generated files are starter code and require application review.

Registration checks command and group paths before modifying the parser. A
failed backend registration does not retain the attempted path. The shared
`CommandRegistrar` protocol lets framework components and applications add
commands without importing Typer.

Hidden commands remain executable by their explicit names. Aliases execute
the same handler and stay out of help output; `command_names` includes every
registered path, including hidden aliases.

An isolatable command adds `--isolated` and `--isolation-exit-code` parser
options. Programmatic execution uses `isolated` and
`isolation_exit_code`. Cache locks are acquired without waiting and released
after handler completion, failure, or cancellation. Command aliases share the
primary command's lock. The default lease is 3600 seconds. An optional key
callback receives only parsed command values; Console hashes its result with
the command path before asking Cache for a lock.
The memory Cache backend coordinates only within its process, so applications
that need exclusion across processes must configure a shared lock-capable
backend such as Redis.

## Execution and errors

`run()` and `invoke()` are synchronous process boundaries. They reject calls
from an active asynchronous task instead of starting a nested runtime.
`execute_async()` runs async handlers in the current runtime. It accepts
typed Python values and skips command-line parsing. Synchronous
handlers execute in AnyIO worker threads. Dependency injection still uses the
application Container. Synchronous handlers must use thread-safe services;
thread-affine resources require an async handler.

Console waits for synchronous worker completion before propagating
cancellation. This keeps command resources alive until user code exits.

`ConsoleExitError` carries an operating-system status from 0 through 255.
Other `Exception` values are reported through Foundation when an Application
is active. Console writes a concise error and returns status 1. Cancellation
propagates through Foundation cleanup. The POSIX process entry point maps
untrapped SIGINT and SIGTERM to statuses 130 and 143, then completes
Application cleanup. SIGQUIT is handled where the platform provides it.
`Console.trap()` registers sync or async callbacks for supported signals
during CLI command execution; a trapped signal runs its callback without
cancelling the command. `CommandFinished` records the final status. A direct
CLI `KeyboardInterrupt` reports status 130 through Click. Programmatic
cancellation continues to propagate, and `execute_async()` does not expose
process signal traps.

## Shared contracts

`CommandHandler`, `ConsoleCommand`, `CommandRegistrar`, `ConsoleOutput`, and
`ProgressTask` are defined once under `titanspan.contracts.console`. The
top-level `titanspan.contracts` module re-exports the same objects. Console
and `TerminalOutput` implement these boundaries without exposing Typer or
Rich types.

## Limitations

Console does not scan arbitrary application modules or generate a complete
application scaffold. Event cache commands require `events.manifest_path`.

`execute_async()` does not invoke the parser or coerce input strings. Callers
must provide typed values for the command's declared arguments and options.
Application-aware commands dispatch `CommandStarting` before handler execution
and `CommandFinished` with their status afterward. Events include only the
registered command path, exit code, and exception class. Standalone commands
do not initialize the application event dispatcher. `ConsoleStarting` fires
once after application startup and before the first `CommandStarting`; nested
commands reuse the same event. Laravel dispatches `ArtisanStarting` before
console bootstrap and command parsing, so Titanspan retains a timing
difference for application-aware commands and standalone commands have no
application startup event.

POSIX signal handlers are installed only by a CLI process running on its main
thread. Synchronous command handlers finish in their worker before shutdown;
signal cancellation cannot interrupt Python code running in that worker.
Signal traps are process-owned and cannot be registered through
`execute_async()`.

## Verification

- Unit behavior: `tests/unit/console/` and `tests/unit/test_cli.py`.
- Configuration CLI: `tests/unit/config/test_config_cli.py`.
- Foundation integration: `tests/integration/console/`.
- Canonical factory: `tests/integration/console/test_console_lifecycle.py`.
- Artifact generation: `tests/unit/console/test_generators.py` and real
  Console/Application/ASGI coverage in `tests/integration/console/`.
- Installed wheel: `scripts/ci/runtime_smoke.py` verifies trapped and
  untrapped SIGTERM through isolated Console processes.
