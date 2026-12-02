"""Declare console callbacks against the active kernel.

The facade owns no command or dependency registry.
"""

from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from typing import ClassVar

from titancore.contracts.console import Kernel


class Artisan:
    """Proxy console declarations to the selected application kernel.

    Declarations outside console discovery fail explicitly.
    """

    _kernel: ClassVar[ContextVar[Kernel | None]] = ContextVar(
        "titancore_console_kernel", default=None
    )

    @classmethod
    @contextmanager
    def using(cls, kernel: Kernel) -> Generator[None]:
        """Scope discovery to one application-owned console kernel.

        Args:
            kernel: Console declaration target.

        Yields:
            Control while console routes are loaded.
        """
        token = cls._kernel.set(kernel)
        try:
            yield
        finally:
            cls._kernel.reset(token)

    @classmethod
    async def call(cls, arguments: str | Sequence[str]) -> int:
        """Invoke another command in the selected application kernel.

        Args:
            arguments: Command text or a native argument sequence.

        Returns:
            The nested command's exit status.
        """
        kernel = cls._kernel.get()
        if kernel is None:
            message = "Programmatic commands require an active kernel."
            raise RuntimeError(message)
        return await kernel.call(arguments)

    @classmethod
    def command(cls, name: str, callback: Callable[..., object]) -> None:
        """Declare a command in the native console parser.

        Args:
            name: Colon-separated command name.
            callback: Application callback.
        """
        kernel = cls._kernel.get()
        if kernel is None:
            message = "Console declarations require an active kernel."
            raise RuntimeError(message)
        kernel.command(name, callback)


__all__ = ["Artisan"]
