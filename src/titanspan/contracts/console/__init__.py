"""Define shared command registration and terminal output contracts.

The contracts expose native Python values and do not depend on a CLI backend.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from typing import Protocol, runtime_checkable

type CommandHandler = Callable[..., object]
type PromptSuggestions = Sequence[str] | Callable[[str], Sequence[str]]


@runtime_checkable
class ConsoleCommand(Protocol):
    """Describe an injectable command object with one ``handle`` method.

    The Container constructs command instances for each invocation.
    """

    handle: CommandHandler


@runtime_checkable
class CommandRegistrar(Protocol):
    """Describe the shared command registration boundary.

    Component providers use this protocol to add commands without depending
    on Typer or the concrete Console implementation.
    """

    def register_command(  # noqa: PLR0913
        self,
        name: str,
        handler: CommandHandler | type[ConsoleCommand],
        *,
        description: str | None = None,
        with_application: bool = True,
        isolatable: bool = False,
        isolation_ttl: float = 3600.0,
        isolation_key: Callable[[Mapping[str, object]], str] | None = None,
        hidden: bool = False,
        aliases: Sequence[str] = (),
    ) -> None:
        """Register a function or injectable command class.

        Args:
            name: Unique command name within the selected group.
            handler: Callable or class with an injectable ``handle`` method.
            description: Optional text shown in command help.
            with_application: Whether to use Application startup and cleanup.
            isolatable: Whether callers can request one active command run.
            isolation_ttl: Lock lease in seconds; defaults to one hour.
            isolation_key: Optional identifier derived from typed inputs.
            hidden: Whether to omit the command from generated help.
            aliases: Additional command names for the same handler.

        Raises:
            ValueError: If the name or handler is invalid or already exists.
        """
        ...


@runtime_checkable
class ProgressTask(Protocol):
    """Describe a progress handle exposed to command handlers.

    The output provider owns the display for the surrounding context lifetime.
    """

    def advance(self, amount: int = 1) -> None:
        """Advance the displayed task by a positive number of steps.

        Args:
            amount: Number of completed steps to add.
        """
        ...

    def complete(self) -> None:
        """Mark the displayed task as complete.

        Implementations set progress to the configured total.
        """
        ...


@runtime_checkable
class ConsoleOutput(Protocol):
    """Write terminal output and manage command prompts.

    Implementations must treat supplied strings as plain text.
    """

    def write(self, message: str) -> None:
        """Write plain text to standard output without markup parsing.

        Args:
            message: Text displayed to the user.
        """
        ...

    def write_error(self, message: str) -> None:
        """Write plain text to standard error without markup parsing.

        Args:
            message: Error text displayed to the user.
        """
        ...

    def table(
        self,
        headers: Sequence[str],
        rows: Iterable[Sequence[str]],
    ) -> None:
        """Render a table with one value for each header per row.

        Args:
            headers: Ordered column labels.
            rows: Rows whose values correspond to ``headers``.

        Raises:
            ValueError: If a row has a different number of values.
        """
        ...

    def confirm(self, prompt: str, *, default: bool = False) -> bool:
        """Ask for confirmation using a safe, explicit default.

        Args:
            prompt: Question displayed to the user.
            default: Answer used when the user submits an empty response.

        Returns:
            The user's answer or the supplied default.
        """
        ...

    def ask(self, prompt: str, *, default: str | None = None) -> str:
        """Read one text response with an optional default value.

        Args:
            prompt: Question displayed to the user.
            default: Value returned when the user submits an empty response.

        Returns:
            The text entered by the user or the supplied default.
        """
        ...

    def anticipate(
        self,
        prompt: str,
        suggestions: PromptSuggestions,
        *,
        default: str | None = None,
    ) -> str:
        """Read free text with static or input-dependent suggestions.

        Suggestions assist entry without restricting the accepted response.

        Args:
            prompt: Question displayed to the user.
            suggestions: Values or callback that returns values for a prefix.
            default: Value returned when the user submits an empty response.

        Returns:
            The text entered by the user or the supplied default.
        """
        ...

    def secret(self, prompt: str, *, default: str | None = None) -> str:
        """Read one response without echoing typed characters.

        Args:
            prompt: Question displayed to the user.
            default: Value returned when the user submits an empty response.

        Returns:
            The secret entered by the user or the supplied default.
        """
        ...

    def choice(
        self,
        prompt: str,
        choices: Sequence[str],
        *,
        default: str | None = None,
        attempts: int | None = None,
    ) -> str | None:
        """Read and validate one response from the available choices.

        A missing attempt limit retries until a configured value is entered.

        Args:
            prompt: Question displayed to the user.
            choices: Distinct, non-empty values accepted by the prompt.
            default: Choice returned when the user submits an empty response.
            attempts: Positive maximum prompt count, or ``None`` for no limit.

        Returns:
            The selected choice, or ``None`` when attempts are exhausted.

        Raises:
            ValueError: If the choices or default are invalid.
        """
        ...

    def choices(
        self,
        prompt: str,
        choices: Sequence[str],
        *,
        default: Sequence[str] = (),
    ) -> tuple[str, ...] | None:
        """Select several configured values through an interactive prompt.

        Args:
            prompt: Question displayed to the user.
            choices: Distinct values available for selection.
            default: Values selected before the prompt opens.

        Returns:
            Selected values in configured order, or ``None`` when cancelled.

        Raises:
            ValueError: If the choices or defaults are invalid.
        """
        ...

    def progress(
        self,
        total: int,
        description: str,
    ) -> AbstractContextManager[ProgressTask]:
        """Create a bounded progress display for a known amount of work.

        Args:
            total: Non-negative number of expected steps.
            description: Short task description.

        Returns:
            A context manager that owns the terminal progress display.

        Raises:
            ValueError: If ``total`` is negative.
        """
        ...


__all__ = [
    "CommandHandler",
    "CommandRegistrar",
    "ConsoleCommand",
    "ConsoleOutput",
    "ProgressTask",
    "PromptSuggestions",
]
