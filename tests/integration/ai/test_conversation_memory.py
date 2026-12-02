"""Verify conversation memory uses existing Redis graph checkpoints.

Public history projections contain dialogue instead of native graph messages.
"""

import json
from collections.abc import Callable
from typing import cast
from uuid import uuid4

import httpx2
import pytest
from tests.fixtures.ai_provider import configuration, openai_response

from titancore.ai import AIManager
from titancore.cache import Repository

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_conversation_history_survives_restart_and_can_be_forgotten(
    checkpoint_redis_url: str,
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
) -> None:
    """Restore native conversation history and clear only the selected thread.

    Args:
        checkpoint_redis_url: Redis server with JSON and search capabilities.
        http_transport: Installer for the real SDK's transport boundary.
    """
    user_inputs: list[list[str]] = []

    def respond(request: httpx2.Request) -> httpx2.Response:
        """Capture user messages after native checkpoint restoration.

        Args:
            request: Actual serialized SDK request.

        Returns:
            The next assistant response.
        """
        data = cast("dict[str, object]", json.loads(request.content))
        messages = cast("list[dict[str, str]]", data["messages"])
        user_inputs.append(
            [item["content"] for item in messages if item["role"] == "user"]
        )
        return openai_response({"role": "assistant", "content": "hello"})

    http_transport(respond)
    prefix = f"conversation:{uuid4().hex}"
    cache = Repository(checkpoint_redis_url, prefix=prefix)
    manager = AIManager(configuration("openai"), cache=cache)
    try:
        agent = manager.agent("support").for_thread("customer-one")
        await agent.prompt("First question")
    finally:
        await manager.close()
        await cache.close()

    cache = Repository(checkpoint_redis_url, prefix=prefix)
    manager = AIManager(configuration("openai"), cache=cache)
    try:
        agent = manager.agent("support").for_thread("customer-one")
        await agent.prompt("Second question")
        assert user_inputs == [
            ["First question"],
            ["First question", "Second question"],
        ]
        conversation = manager.conversation("support", "customer-one")
        messages = await conversation.messages()
        assert [(item.role, item.content) for item in messages] == [
            ("user", "First question"),
            ("assistant", "hello"),
            ("user", "Second question"),
            ("assistant", "hello"),
        ]
        assert (
            await manager.conversation("other", "customer-one").messages() == []
        )
        await conversation.forget()
        assert await conversation.messages() == []
    finally:
        await manager.close()
        await cache.close()
