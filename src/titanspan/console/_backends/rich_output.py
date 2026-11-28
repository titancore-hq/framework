"""Adapt Rich terminal primitives to the native output contract.

This module is private to the Console component.
"""

from collections.abc import Generator, Iterable, Sequence
from contextlib import AbstractContextManager, contextmanager

from rich.console import Console as RichConsole
from rich.progress import Progress, TaskID
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from titanspan.console.exceptions import ConsoleOutputError
from titanspan.contracts.console import ProgressTask

_INVALID_CHOICES_ERROR = (
    "Choice prompts require distinct, non-empty values without padding."
)
_INVALID_CHOICE_DEFAULT_ERROR = (
    "A choice prompt default must be one of its configured values."
)
_INVALID_PROMPT_RESPONSE_ERROR = "Terminal prompts must return text values."


class _RichProgressTask:
    """Expose one Rich progress task through the native progress contract.

    The progress context owns the Rich task's lifetime.
    """

    def __init__(
        self,
        progress: Progress,
        task_id: TaskID,
        total: int,
    ) -> None:
        """Retain the Rich task handle and its known completion count.

        Args:
            progress: Rich progress display that owns the task.
            task_id: Identifier returned when the task was created.
            total: Expected number of steps.
        """
        self._progress = progress
        self._task_id = task_id
        self._total = total

    def advance(self, amount: int = 1) -> None:
        """Advance the task by a positive number of steps.

        Args:
            amount: Number of completed steps to add.

        Raises:
            ValueError: If ``amount`` is not positive.
        """
        if amount <= 0:
            message = "Progress advances must be positive."
            raise ConsoleOutputError(message)
        self._progress.advance(self._task_id, amount)

    def complete(self) -> None:
        """Set the task's completed count to its known total.

        Rich remains responsible for updating the terminal display.
        """
        self._progress.update(self._task_id, completed=self._total)

    _progress: Progress
    _task_id: TaskID
    _total: int


class RichConsoleOutput:
    """Implement native terminal output with Rich rendering primitives.

    Supplied message text is rendered without markup interpretation.
    """

    def __init__(self) -> None:
        """Create stdout and stderr writers for current process streams.

        Rich captures the stream objects when each Console is constructed.
        """
        self._stdout = RichConsole(markup=False)
        self._stderr = RichConsole(stderr=True, markup=False)

    def write(self, message: str) -> None:
        """Write plain text to standard output.

        Args:
            message: Text displayed to the user.
        """
        self._stdout.print(Text(message))

    def write_error(self, message: str) -> None:
        """Write plain error text to standard error.

        Args:
            message: Error text displayed to the user.
        """
        self._stderr.print(Text(message, style="red"))

    def table(
        self,
        headers: Sequence[str],
        rows: Iterable[Sequence[str]],
    ) -> None:
        """Render validated rows in a Rich table.

        Args:
            headers: Ordered column labels.
            rows: Rows with one value per header.

        Raises:
            ValueError: If no headers exist or a row width differs.
        """
        if not headers:
            message = "A table requires at least one header."
            raise ConsoleOutputError(message)
        table = Table()
        for header in headers:
            table.add_column(Text(header))
        for row in rows:
            if len(row) != len(headers):
                message = "Table rows must match the header count."
                raise ConsoleOutputError(message)
            table.add_row(*(Text(value) for value in row))
        self._stdout.print(table)

    def confirm(self, prompt: str, *, default: bool = False) -> bool:
        """Ask for a terminal confirmation with an explicit default.

        Args:
            prompt: Question displayed to the user.
            default: Answer used when the user submits an empty response.

        Returns:
            The user's answer or the supplied default.
        """
        return Confirm.ask(
            Text(prompt, style="prompt"), default=default, console=self._stdout
        )

    def ask(self, prompt: str, *, default: str | None = None) -> str:
        """Read one text response through Rich's validated prompt loop.

        Args:
            prompt: Question displayed to the user.
            default: Value returned when the user submits an empty response.

        Returns:
            The text entered by the user or the supplied default.
        """
        styled_prompt = Text(prompt, style="prompt")
        if default is None:
            response = Prompt.ask(styled_prompt, console=self._stdout)
        else:
            response = Prompt.ask(
                styled_prompt,
                default=default,
                console=self._stdout,
            )
        return _text_response(response)

    def secret(self, prompt: str, *, default: str | None = None) -> str:
        """Read a response using Rich's hidden terminal input.

        Args:
            prompt: Question displayed to the user.
            default: Value returned when the user submits an empty response.

        Returns:
            The secret entered by the user or the supplied default.
        """
        styled_prompt = Text(prompt, style="prompt")
        if default is None:
            response = Prompt.ask(
                styled_prompt,
                password=True,
                show_default=False,
                console=self._stdout,
            )
        else:
            response = Prompt.ask(
                styled_prompt,
                password=True,
                show_default=False,
                default=default,
                console=self._stdout,
            )
        return _text_response(response)

    def choice(
        self,
        prompt: str,
        choices: Sequence[str],
        *,
        default: str | None = None,
    ) -> str:
        """Read one configured value and let Rich retry invalid responses.

        Args:
            prompt: Question displayed to the user.
            choices: Distinct, non-empty values accepted by the prompt.
            default: Choice returned when the user submits an empty response.

        Returns:
            The selected choice.

        Raises:
            ConsoleOutputError: If the choice list or default is invalid.
        """
        values = tuple(choices)
        if (
            isinstance(choices, str)
            or not values
            or any(not value or value != value.strip() for value in values)
            or len(set(values)) != len(values)
        ):
            raise ConsoleOutputError(_INVALID_CHOICES_ERROR)
        if default is not None and default not in values:
            raise ConsoleOutputError(_INVALID_CHOICE_DEFAULT_ERROR)

        styled_prompt = Text(prompt, style="prompt")
        if default is None:
            response = Prompt.ask(
                styled_prompt,
                choices=list(values),
                console=self._stdout,
            )
        else:
            response = Prompt.ask(
                styled_prompt,
                choices=list(values),
                default=default,
                console=self._stdout,
            )
        return _text_response(response)

    def progress(
        self,
        total: int,
        description: str,
    ) -> AbstractContextManager[ProgressTask]:
        """Create a context-managed progress display.

        Args:
            total: Non-negative number of expected steps.
            description: Short task description.

        Returns:
            A context manager that owns the Rich progress display.

        Raises:
            ValueError: If ``total`` is negative.
        """
        if total < 0:
            message = "Progress totals cannot be negative."
            raise ConsoleOutputError(message)
        return self._progress(total, description)

    @contextmanager
    def _progress(
        self,
        total: int,
        description: str,
    ) -> Generator[ProgressTask, None, None]:
        """Own the Rich progress display for exactly one context lifetime.

        Args:
            total: Non-negative number of expected steps.
            description: Short task description.

        Yields:
            A native handle for the created Rich progress task.
        """
        with Progress(console=self._stdout) as progress:
            task_id = progress.add_task(description, total=total)
            yield _RichProgressTask(progress, task_id, total)

    _stdout: RichConsole
    _stderr: RichConsole


def _text_response(response: object) -> str:
    """Constrain Rich's dynamically typed prompt result to native text.

    Args:
        response: Value returned by the third-party prompt implementation.

    Returns:
        The validated text response.

    Raises:
        ConsoleOutputError: If Rich returns a value outside the text contract.
    """
    if not isinstance(response, str):
        raise ConsoleOutputError(_INVALID_PROMPT_RESPONSE_ERROR)
    return response


__all__ = ["RichConsoleOutput"]
