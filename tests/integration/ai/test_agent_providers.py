"""Exercise real model SDKs and agent execution through HTTP transports.

Scripted transport responses avoid paid model calls while retaining the
provider serialization, tool loop, and streaming boundaries.
"""

import json
import threading
from collections.abc import Callable
from typing import cast

import httpx2
import pytest
from pydantic import BaseModel
from tests.fixtures.ai_provider import configuration

from titancore.ai import AIManager

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
async def test_provider_prompt_and_usage(
    provider: str,
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
) -> None:
    """Run both native provider SDKs through the common prompt API.

    Args:
        provider: Supported model provider.
        http_transport: Installer for the in-process transport.
    """

    def respond(request: httpx2.Request) -> httpx2.Response:
        """Return a valid native provider response.

        Args:
            request: Actual serialized SDK request.

        Returns:
            A protocol-compatible response.
        """
        assert request.method == "POST"
        if provider == "openai":
            return httpx2.Response(
                200,
                json={
                    "id": "test",
                    "object": "chat.completion",
                    "created": 0,
                    "model": "test-model",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "hello",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 2,
                        "completion_tokens": 1,
                        "total_tokens": 3,
                    },
                },
            )
        return httpx2.Response(
            200,
            json={
                "id": "test",
                "type": "message",
                "role": "assistant",
                "model": "test-model",
                "content": [{"type": "text", "text": "hello"}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 2, "output_tokens": 1},
            },
        )

    http_transport(respond)
    manager = AIManager(configuration(provider))
    try:
        agent = manager.agent("assistant").instructions("Be concise.")
        result = await agent.prompt("Hello")
        assert result.text == "hello"
        assert result.output == "hello"
        assert result.usage == {
            "input_tokens": 2,
            "output_tokens": 1,
            "total_tokens": 3,
        }
    finally:
        await manager.close()


async def test_agent_executes_sync_tools_in_native_threads(
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
) -> None:
    """Delegate tool execution and model continuation to the agent engine.

    Args:
        http_transport: Installer for the in-process transport.
    """
    threads: list[int] = []
    requests = 0

    def double(value: int) -> int:
        """Double the supplied integer.

        Args:
            value: Integer to double.

        Returns:
            The doubled value.
        """
        threads.append(threading.get_ident())
        return value * 2

    def respond(request: httpx2.Request) -> httpx2.Response:
        """Require one real tool call before returning the final answer.

        Args:
            request: Actual serialized SDK request.

        Returns:
            A tool request or final assistant response.
        """
        nonlocal requests
        requests += 1
        body = cast("dict[str, object]", json.loads(request.content))
        assert body["model"] == "test-model"
        message: dict[str, object] = {"role": "assistant", "content": "10"}
        if requests == 1:
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "tool-one",
                        "type": "function",
                        "function": {
                            "name": "double",
                            "arguments": '{"value":5}',
                        },
                    }
                ],
            }
        else:
            messages = cast("list[dict[str, object]]", body["messages"])
            assert messages[-1]["role"] == "tool"
            assert messages[-1]["content"] == "10"
        return httpx2.Response(
            200,
            json={
                "id": "test",
                "object": "chat.completion",
                "created": 0,
                "model": "test-model",
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": "tool_calls"
                        if requests == 1
                        else "stop",
                    }
                ],
            },
        )

    http_transport(respond)
    manager = AIManager(configuration("openai"))
    try:
        result = await manager.agent().tools([double]).prompt("Double five")
        assert result.text == "10"
        assert len(threads) == 1
        assert threads[0] != threading.get_ident()
    finally:
        await manager.close()


async def test_agent_structured_output_uses_pydantic(
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
) -> None:
    """Use the delegated tool strategy for an application output schema.

    Args:
        http_transport: Installer for the in-process transport.
    """

    class Summary(BaseModel):
        """Declare the required application answer.

        Pydantic validates the provider's structured response.
        """

        answer: str

    def respond(_request: httpx2.Request) -> httpx2.Response:
        """Return the schema tool call expected by the native agent.

        Args:
            _request: Serialized provider request.

        Returns:
            A structured output tool call.
        """
        return httpx2.Response(
            200,
            json={
                "id": "test",
                "object": "chat.completion",
                "created": 0,
                "model": "test-model",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "schema-one",
                                    "type": "function",
                                    "function": {
                                        "name": "Summary",
                                        "arguments": '{"answer":"typed"}',
                                    },
                                }
                            ],
                        },
                    }
                ],
            },
        )

    http_transport(respond)
    manager = AIManager(configuration("openai"))
    try:
        response = await manager.agent().schema(Summary).prompt("Summarize")
        assert isinstance(response.output, Summary)
        assert response.output.answer == "typed"
    finally:
        await manager.close()
