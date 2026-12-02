"""Verify tool adapter naming and asynchronous invocation boundaries.

Native tool schemas and execution remain provided by the dependency.
"""

import pytest
from tests.unit.ai.async_tool import AsyncTool

from titancore.ai import AIError
from titancore.ai.tools.factory import Factory
from titancore.parallel import ParallelManager

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


async def test_callable_instance_is_awaited() -> None:
    """Await an asynchronous callable rather than return its coroutine.

    Real native argument validation retains the original input schema.
    """
    parallel = ParallelManager()
    try:
        tools = await Factory(parallel).build([AsyncTool()])
        assert tools[0].name == "AsyncTool"
        assert await tools[0].ainvoke({"value": "ready"}) == "ready"
    finally:
        await parallel.close()


async def test_duplicate_tool_names_are_rejected() -> None:
    """Reject ambiguous names before the graph can overwrite a tool.

    Distinct tool identities must have distinct model-facing names.
    """
    parallel = ParallelManager()
    try:
        with pytest.raises(AIError, match="unique"):
            await Factory(parallel).build([AsyncTool(), AsyncTool()])
    finally:
        await parallel.close()


async def test_invalid_tool_is_rejected() -> None:
    """Reject objects without a callable invocation boundary.

    The framework reports a domain failure before model execution.
    """
    parallel = ParallelManager()
    try:
        with pytest.raises(AIError, match="callable"):
            await Factory(parallel).build([object()])
    finally:
        await parallel.close()
