"""Define the public AI agent contract.

Framework implementations retain execution and lifecycle ownership.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self

from pydantic import BaseModel

if TYPE_CHECKING:
    from collections.abc import AsyncIterable, AsyncIterator, Iterable, Sequence

    from titancore.contracts.ai.response import Response


class Agent[OutputT](Protocol):
    """Define the public AI agent boundary.

    Implementations compose existing framework services.
    """

    def instructions(self, text: str) -> Self:
        """Select the agent's system instructions.

        Args:
            text: Application-owned instructions.

        Returns:
            A new agent configuration.
        """
        ...

    def using(self, provider: str, model: str | None = None) -> Self:
        """Select a supported provider and optional model override.

        Args:
            provider: OpenAI or Anthropic provider name.
            model: Configured provider model override.

        Returns:
            A new agent configuration.
        """
        ...

    def tools(self, tools: Sequence[object]) -> Self:
        """Select application functions exposed as model tools.

        Args:
            tools: Annotated sync or async functions with descriptions.

        Returns:
            A new agent configuration.
        """
        ...

    def schema[ModelT: BaseModel](self, model: type[ModelT]) -> Agent[ModelT]:
        """Require a native Pydantic structured output model.

        Args:
            model: Application output schema.

        Returns:
            A configuration with the selected output type.
        """
        ...

    def for_thread(self, thread_id: str) -> Self:
        """Retain conversation state in the existing Redis checkpoints.

        Args:
            thread_id: Application-owned conversation identifier.

        Returns:
            A new agent configuration for this conversation.
        """
        ...

    def map(
        self, prompts: Iterable[str] | AsyncIterable[str]
    ) -> AsyncIterator[Response[OutputT]]:
        """Process a lazy prompt iterable with bounded framework concurrency.

        Args:
            prompts: Independent prompt inputs in their desired result order.

        Yields:
            Agent responses without materializing all pending inputs.
        """
        ...

    async def batch(
        self, prompts: Sequence[str]
    ) -> Sequence[Response[OutputT]]:
        """Collect bounded prompt processing into an ordered result list.

        Args:
            prompts: Independent prompt inputs.

        Returns:
            Responses preserving the supplied prompt order.
        """
        ...

    async def prompt(self, text: str) -> Response[OutputT]:
        """Prompt the delegated agent and await its final response.

        Args:
            text: User input supplied to the agent.

        Returns:
            Assistant text, typed output, and normalized token usage.
        """
        ...

    def stream(self, text: str) -> AsyncIterator[str]:
        """Yield assistant text deltas using native async streaming.

        Args:
            text: User input supplied to the agent.

        Yields:
            Assistant text chunks without native message objects.
        """
        ...


__all__ = ["Agent"]
