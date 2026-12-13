"""Verify AI services use the application graph and public contracts.

Real Redis checkpoints and SDK transports retain their owning adapters.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest
from tests.fixtures.ai_provider import configuration, openai_response
from tests.fixtures.report_state import ReportState

from titancore import Application
from titancore.ai import AIError, AIServiceProvider
from titancore.cache import CacheServiceProvider
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.contracts.ai import Embeddings
from titancore.facades import AI
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.parallel import ParallelServiceProvider

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    import httpx2

    from titancore.contracts.ai import AIManager as AIManagerContract

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_application_services_expose_complete_ai_contracts(
    tmp_path: Path,
    checkpoint_redis_url: str,
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
) -> None:
    """Use facade builders and memory through application-owned resources.

    Args:
        tmp_path: Isolated application root.
        checkpoint_redis_url: Real Redis with JSON and search modules.
        http_transport: Installer for the native provider HTTP transport.
    """
    http_transport(
        lambda _request: openai_response(
            {"role": "assistant", "content": "ready"}
        )
    )
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("ai", configuration("openai"))
    config.set("cache.url", checkpoint_redis_url)
    config.set("cache.prefix", uuid4().hex)
    application.register(CacheServiceProvider())
    application.register(ConcurrencyServiceProvider())
    application.register(ParallelServiceProvider())
    application.register(AIServiceProvider())

    def increment(state: ReportState) -> ReportState:
        """Return a deterministic state transformation.

        Args:
            state: Current workflow fields.

        Returns:
            The updated application state.
        """
        return {"value": state.get("value", 0) + 1}

    async def inputs() -> AsyncIterator[tuple[str, ReportState]]:
        """Supply workflow inputs without materializing a whole collection.

        Yields:
            Named independent workflow states.
        """
        yield "batch", {"value": 1}

    async with application:
        embeddings = await application.get(Embeddings)
        assert await embeddings.embed([]) == []
        manager: AIManagerContract = await AI.manager()
        agent = (await AI.agent("support")).for_thread("customer")
        assert (await agent.prompt("Hello")).text == "ready"
        history = await AI.conversation("support", "customer")
        assert [item.content for item in await history.messages()] == [
            "Hello",
            "ready",
        ]
        assert await manager.conversation("other", "customer").messages() == []
        workflow = await AI.workflow("increment", ReportState)
        workflow.node("increment", increment).start_at("increment")
        workflow.finish_at("increment")
        assert await workflow.run({"value": 1}, thread_id="first") == {
            "value": 2
        }
        assert [item async for item in workflow.map(inputs())] == [
            ("batch", {"value": 2})
        ]
        await history.forget()
        assert await history.messages() == []
    with pytest.raises(AIError, match="closed"):
        await agent.prompt("After shutdown")
