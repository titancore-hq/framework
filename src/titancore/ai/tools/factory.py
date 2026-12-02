"""Adapt application callbacks and container-resolved tool classes.

The native tool factory owns schemas and argument validation.
"""

from __future__ import annotations

import inspect
from functools import partial
from typing import TYPE_CHECKING, cast

from langchain_core.tools import BaseTool, StructuredTool

from titancore.ai.exceptions import (
    DUPLICATE_TOOL_MESSAGE,
    INVALID_TOOL_MESSAGE,
    AIError,
)
from titancore.support.resolution import resolve_instance_async

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from titancore.contracts.container import Container
    from titancore.contracts.parallel import ParallelManager


class Factory:
    """Build native tools while keeping application services in constructors.

    Method arguments remain the model-facing input schema.
    """

    def __init__(
        self, parallel: ParallelManager, container: Container | None = None
    ) -> None:
        """Retain the framework dependency resolver for class tools.

        Args:
            parallel: Existing framework worker execution service.
            container: Existing application container.
        """
        self._container = container
        self._parallel = parallel

    async def build(self, tools: Sequence[object]) -> list[BaseTool]:
        """Adapt annotated functions or objects exposing a handle method.

        Args:
            tools: Application functions, tool classes, or tool objects.

        Returns:
            Native tool definitions used only by the agent integration.
        """
        result: list[BaseTool] = []
        names: set[str] = set()
        for source in tools:
            tool = await resolve_instance_async(source, self._container)
            action = getattr(tool, "handle", tool)
            if not callable(action):
                raise AIError(INVALID_TOOL_MESSAGE)
            callback = action
            if not inspect.isroutine(callback) and not isinstance(
                callback, partial
            ):
                callback = callback.__call__
            # Application callable objects enter native schema inference here.
            callback = cast("Callable[..., object]", callback)
            asynchronous = inspect.iscoroutinefunction(callback)
            name = (
                type(tool).__name__
                if hasattr(tool, "handle")
                else getattr(action, "__name__", type(tool).__name__)
            )
            if name in names:
                raise AIError(DUPLICATE_TOOL_MESSAGE)
            names.add(name)
            result.append(
                StructuredTool.from_function(
                    func=None if asynchronous else callback,
                    coroutine=(
                        cast("Callable[..., Awaitable[object]]", callback)
                        if asynchronous
                        else self._in_thread(callback)
                    ),
                    name=name,
                    description=inspect.getdoc(callback),
                )
            )
        return result

    def _in_thread(
        self, callback: Callable[..., object]
    ) -> Callable[..., Awaitable[object]]:
        """Dispatch blocking tools through the configured framework workers.

        Args:
            callback: Original callable whose signature defines its schema.

        Returns:
            Asynchronous execution adapter for the native tool factory.
        """

        async def invoke(*args: object, **kwargs: object) -> object:
            """Run blocking I/O without transferring live objects to processes.

            Args:
                args: Validated positional tool inputs.
                kwargs: Validated named tool inputs.

            Returns:
                Tool result from the framework thread worker.
            """
            tasks = [partial(callback, *args, **kwargs)]
            return (await self._parallel.driver("thread").run(tasks))[0]

        return invoke


__all__: list[str] = []
