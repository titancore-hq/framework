"""Adapt native agents with an immutable fluent application interface.

The delegated engine owns tool loops, output validation, and model streaming.
"""

from __future__ import annotations

from asyncio import Lock
from contextlib import aclosing
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Protocol, Self, cast

from langchain.agents import (
    create_agent,  # pyright: ignore[reportUnknownVariableType]
)
from langchain.agents.structured_output import ToolStrategy
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
)

# The native graph distribution currently omits its typing marker.
from langgraph.graph.state import (  # pyright: ignore[reportMissingTypeStubs]
    CompiledStateGraph,  # pyright: ignore[reportMissingTypeStubs]
)
from pydantic import BaseModel

from titancore.ai.agents.response import Response
from titancore.ai.checkpoints.configuration import thread_config
from titancore.ai.exceptions import AIError
from titancore.auth.exceptions import AuthenticationError
from titancore.authorization.exceptions import AuthorizationError
from titancore.contracts.ai.agent import Agent as AgentContract
from titancore.validation.exceptions import ValidationError

if TYPE_CHECKING:
    from collections.abc import (
        AsyncGenerator,
        AsyncIterable,
        AsyncIterator,
        Awaitable,
        Iterable,
        Mapping,
        Sequence,
    )

    from langchain_core.runnables import RunnableConfig

    from titancore.ai.resources import Resources
from titancore.ai.processing.batch import map_batches

# Dynamic state and model output stay inside the native graph boundary.
type _AgentGraph = CompiledStateGraph[Any, None, Any, Any]


class _InvocableGraph(Protocol):
    """Invocation subset of the native agent graph used here.

    The native overloads stay behind this narrow protocol boundary.
    """

    def ainvoke(
        self, data: object, config: object = None, **kwargs: object
    ) -> Awaitable[object]:
        """Run the agent graph once with durable execution.

        Args:
            data: Graph input messages.
            config: Runnable configuration for this invocation.
            kwargs: Native execution options such as durability.

        Returns:
            The resulting graph state output.
        """
        ...


@dataclass(frozen=True)
class Agent[OutputT](AgentContract[OutputT]):
    """Configure one reusable agent without sharing conversation state.

    Persistent conversations require an explicitly selected thread.
    """

    _name: str
    _resources: Resources
    _instructions: str = ""
    _provider: str | None = None
    _model: str | None = None
    _tools: tuple[object, ...] = ()
    _schema: type[BaseModel] | None = None
    _thread_id: str | None = None
    _compiled: _AgentGraph | None = field(default=None, init=False, repr=False)
    _compile_lock: Lock = field(default_factory=Lock, init=False, repr=False)

    def instructions(self, text: str) -> Self:
        """Select the agent's system instructions.

        Args:
            text: Application-owned instructions.

        Returns:
            A new agent configuration.
        """
        return replace(self, _instructions=text)

    def using(self, provider: str, model: str | None = None) -> Self:
        """Select a supported provider and optional model override.

        Args:
            provider: OpenAI or Anthropic provider name.
            model: Configured provider model override.

        Returns:
            A new agent configuration.
        """
        return replace(self, _provider=provider, _model=model)

    def tools(self, tools: Sequence[object]) -> Self:
        """Select application functions exposed as model tools.

        Args:
            tools: Annotated sync or async functions with descriptions.

        Returns:
            A new agent configuration.
        """
        return replace(self, _tools=tuple(tools))

    def schema[ModelT: BaseModel](self, model: type[ModelT]) -> Agent[ModelT]:
        """Require a native Pydantic structured output model.

        Args:
            model: Application output schema.

        Returns:
            A configuration with the selected output type.
        """
        return cast("Agent[ModelT]", replace(self, _schema=model))

    def for_thread(self, thread_id: str) -> Self:
        """Retain conversation state in the existing Redis checkpoints.

        Args:
            thread_id: Application-owned conversation identifier.

        Returns:
            A new agent configuration for this conversation.
        """
        thread_config("agent", self._name, thread_id)
        return replace(self, _thread_id=thread_id)

    async def map(
        self, prompts: Iterable[str] | AsyncIterable[str]
    ) -> AsyncIterator[Response[OutputT]]:
        """Process a lazy prompt iterable with bounded framework concurrency.

        Args:
            prompts: Independent prompt inputs in their desired result order.

        Yields:
            Agent responses without materializing all pending inputs.
        """
        self._resources.ensure_open()
        async for response in map_batches(
            prompts,
            self.prompt,
            self._resources.concurrency,
            1 if self._thread_id is not None else self._resources.models.limit,
        ):
            yield response

    async def batch(self, prompts: Sequence[str]) -> list[Response[OutputT]]:
        """Collect bounded prompt processing into an ordered result list.

        Args:
            prompts: Independent prompt inputs.

        Returns:
            Responses preserving the supplied prompt order.
        """
        return [response async for response in self.map(prompts)]

    async def prompt(self, text: str) -> Response[OutputT]:
        """Prompt the delegated agent and await its final response.

        Args:
            text: User input supplied to the agent.

        Returns:
            Assistant text, typed output, and normalized token usage.
        """
        config: RunnableConfig = (
            thread_config("agent", self._name, self._thread_id)
            if self._thread_id is not None
            else {}
        )
        self._resources.ensure_open()
        try:
            graph = await self._graph()
            # The native overload leaves its optional Command generic open.
            invoke = cast("_InvocableGraph", graph).ainvoke
            raw = await invoke(
                {"messages": [HumanMessage(content=text)]},
                config,
                durability="sync" if self._thread_id is not None else None,
            )
            response = self._response(cast("Mapping[str, object]", raw))
        except (
            AIError,
            AuthenticationError,
            AuthorizationError,
            ValidationError,
        ):
            raise
        except Exception as error:
            message = "AI agent execution failed."
            self._resources.logger.warning(
                message,
                context={"agent": self._name, "error": type(error).__name__},
            )
            # Provider errors can include request data or credentials.
            raise AIError(message) from None
        else:
            self._resources.logger.info(
                "AI agent completed.",
                context={"agent": self._name, "usage": response.usage},
            )
            return response

    async def stream(self, text: str) -> AsyncIterator[str]:
        """Yield assistant text deltas using native async streaming.

        Args:
            text: User input supplied to the agent.

        Yields:
            Assistant text chunks without native message objects.
        """
        config: RunnableConfig = (
            thread_config("agent", self._name, self._thread_id)
            if self._thread_id is not None
            else {}
        )
        self._resources.ensure_open()
        try:
            graph = await self._graph()
            # Native messages mode yields a message/metadata pair per chunk.
            chunks = cast(
                "AsyncGenerator[tuple[BaseMessage, dict[str, object]], None]",
                graph.astream(  # pyright: ignore[reportUnknownMemberType]
                    {"messages": [HumanMessage(content=text)]},
                    config,
                    stream_mode="messages",
                    durability="sync" if self._thread_id is not None else None,
                ),
            )
            async with aclosing(chunks):
                async for message, _metadata in chunks:
                    if isinstance(message, AIMessageChunk) and message.text:
                        yield str(message.text)
        except (
            AIError,
            AuthenticationError,
            AuthorizationError,
            ValidationError,
        ):
            raise
        except Exception as error:
            message = "AI agent streaming failed."
            self._resources.logger.warning(
                message,
                context={"agent": self._name, "error": type(error).__name__},
            )
            # Provider errors can include request data or credentials.
            raise AIError(message) from None

    async def _graph(self) -> _AgentGraph:
        """Compile a native agent for this immutable configuration.

        Returns:
            Agent graph borrowing the application's native resources.
        """
        self._resources.ensure_open()
        if self._compiled is not None:
            return self._compiled
        async with self._compile_lock:
            if self._compiled is not None:
                return self._compiled
            model = self._resources.models.make(self._provider, self._model)
            saver = (
                await self._resources.checkpoints.get()
                if self._thread_id is not None
                else None
            )
            compiled = cast(
                "_AgentGraph",
                create_agent(
                    model=model,
                    tools=await self._resources.tools.build(self._tools),
                    system_prompt=self._instructions or None,
                    response_format=ToolStrategy(self._schema)
                    if self._schema
                    else None,
                    checkpointer=saver,
                    name=self._name,
                ),
            )

            object.__setattr__(self, "_compiled", compiled)
            return compiled

    def _response(self, raw: Mapping[str, object]) -> Response[OutputT]:
        """Project the native result onto the application response shape.

        Args:
            raw: Completed native graph state.

        Returns:
            Provider-independent assistant response.
        """
        messages = cast("Sequence[BaseMessage]", raw["messages"])
        message = next(
            (
                item
                for item in reversed(messages)
                if isinstance(item, AIMessage)
            ),
            None,
        )
        if message is None:
            reason = "AI providers must return an assistant response."
            raise AIError(reason)
        output = (
            raw.get("structured_response")
            if self._schema
            else str(message.text)
        )
        if self._schema is not None and not isinstance(output, self._schema):
            reason = "AI providers must return the required output schema."
            raise AIError(reason)
        usage = message.usage_metadata
        counts = (
            {}
            if usage is None
            else {
                "input_tokens": usage["input_tokens"],
                "output_tokens": usage["output_tokens"],
                "total_tokens": usage["total_tokens"],
            }
        )
        return Response(str(message.text), cast("OutputT", output), counts)


__all__ = ["Agent"]
