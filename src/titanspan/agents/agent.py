"""Declare and execute agents through native LangChain graphs.

Agent calls use the current application scope.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter
from typing import TYPE_CHECKING, ClassVar, cast
from uuid import uuid4

from dishka.exceptions import NoFactoryError
from structlog import get_logger
from structlog.stdlib import BoundLogger

from titanspan.agents.service_provider import AgentServices
from titanspan.container.injection import current_scope

if TYPE_CHECKING:
    from langchain.agents.middleware.types import (
        AgentState,
        InputAgentState,
        OutputAgentState,
    )
    from langchain.agents.structured_output import (
        ProviderStrategy,
        ToolStrategy,
    )
    from langchain_core.language_models import BaseChatModel
    from langchain_core.messages import AnyMessage
    from langchain_core.runnables import RunnableConfig
    from langchain_core.tools import BaseTool

    # Pyright cannot resolve LangGraph inline types from package stub metadata.
    from langgraph.graph import state  # pyright: ignore[reportMissingTypeStubs]
    from langgraph.types import Command

type AgentInput = str | Sequence[AnyMessage]
type AgentResult = OutputAgentState[object]
type AgentGraph = state.CompiledStateGraph[
    AgentState[object], AgentContext, InputAgentState, AgentResult
]


@dataclass(frozen=True)
class AgentContext:
    """Expose the authorized identity to native tool runtime context.

    Context is invocation-local and separate from checkpointed state.
    """

    user_id: str | None
    memory_namespace: tuple[str, ...] | None


class Agent:
    """Declare instructions, tools and optional native infrastructure.

    Override class attributes in application-owned agent declarations.
    """

    instructions: ClassVar[str | None] = None
    tools: ClassVar[Sequence[BaseTool | Callable[..., object]]] = ()
    model: ClassVar[str | BaseChatModel | None] = None
    response_format: ClassVar[
        type[object] | ProviderStrategy[object] | ToolStrategy[object] | None
    ] = None
    memory: ClassVar[bool] = False
    checkpointing: ClassVar[bool] = False

    @classmethod
    def _identifier(cls) -> str:
        """Describe the application declaration.

        The identifier also separates checkpoint keys for different agents.
        """
        return f"{cls.__module__}.{cls.__qualname__}"

    @classmethod
    async def native(cls) -> AgentGraph:
        """Compile a native graph from the active application's services.

        Supply trusted context and checkpoint configuration when invoking
        this graph directly.
        """
        # Optional AI imports stay outside the core application startup.
        from langchain.agents import (  # noqa: PLC0415
            create_agent,  # pyright: ignore[reportUnknownVariableType]
        )

        services = await current_scope().make(AgentServices)
        return create_agent(
            await services.model(cls.model),
            tools=cls.tools,
            system_prompt=cls.instructions,
            response_format=cls.response_format,
            context_schema=AgentContext,
            store=await services.memory() if cls.memory else None,
            checkpointer=(
                await services.checkpointer() if cls.checkpointing else None
            ),
            name=cls._identifier(),
        )

    @classmethod
    def _invocation(
        cls, user_id: str | None, thread_id: str | None
    ) -> tuple[AgentContext, RunnableConfig | None]:
        """Form native invocation options from trusted application inputs.

        Scope stored conversation state by declaration and user.
        """
        if (cls.memory or cls.checkpointing) and not user_id:
            message = "Supply an authorized user ID for persistent agents."
            raise ValueError(message)
        if cls.checkpointing != bool(thread_id):
            message = "Supply a thread ID only for checkpointed agents."
            raise ValueError(message)

        namespace = None
        if cls.memory and user_id:
            # Native namespace labels cannot contain periods.
            namespace = (
                "agents",
                cls._identifier().encode().hex(),
                "users",
                user_id.encode().hex(),
            )
        config: RunnableConfig | None = None
        if thread_id:
            # Encode each component to prevent ambiguous identifier joins.
            key = json.dumps([cls._identifier(), user_id, thread_id])
            config = {"configurable": {"thread_id": key}}
        return AgentContext(user_id, namespace), config

    @classmethod
    def _input(
        cls, prompt: AgentInput | Command[object]
    ) -> InputAgentState | Command[object]:
        """Translate a prompt into native input state.

        Pass native resume commands to LangGraph unchanged.
        """
        if isinstance(prompt, str):
            return {"messages": [{"role": "user", "content": prompt}]}
        if isinstance(prompt, Sequence):
            return {"messages": list(prompt)}
        return prompt

    @classmethod
    @contextmanager
    def _diagnostics(cls) -> Generator[None]:
        """Record execution timing using the application's logger.

        Log only execution metadata.
        """
        try:
            logger = current_scope().native.get_sync(BoundLogger)
        except NoFactoryError:
            logger = get_logger()
        logger = logger.bind(agent=cls._identifier(), agent_run_id=uuid4().hex)
        start = perf_counter()
        logger.info("agent.started")
        try:
            yield
        except BaseException:
            # Exception details can contain prompts or private tool values.
            logger.error(  # noqa: TRY400
                "agent.failed", duration_seconds=perf_counter() - start
            )
            raise
        else:
            logger.info(
                "agent.completed", duration_seconds=perf_counter() - start
            )

    @classmethod
    async def run(
        cls,
        prompt: AgentInput | Command[object],
        *,
        user_id: str | None = None,
        thread_id: str | None = None,
    ) -> AgentResult:
        """Invoke the native graph and return its complete output state.

        The application authorizes user and thread identifiers.
        """
        context, config = cls._invocation(user_id, thread_id)
        with cls._diagnostics():
            graph = await cls.native()
            # LangGraph types the legacy output as an untyped dictionary.
            return cast(
                "AgentResult",
                await graph.ainvoke(  # pyright: ignore[reportUnknownMemberType]
                    cls._input(prompt), config=config, context=context
                ),
            )

    @classmethod
    async def stream(
        cls,
        prompt: AgentInput | Command[object],
        *,
        user_id: str | None = None,
        thread_id: str | None = None,
    ) -> AsyncIterator[AgentResult]:
        """Yield native state snapshots in LangGraph values mode.

        Use the native graph for other stream modes.
        """
        context, config = cls._invocation(user_id, thread_id)
        with cls._diagnostics():
            graph = await cls.native()
            # The native stream overload leaves command types unknown.
            stream = graph.astream(  # pyright: ignore[reportUnknownMemberType]
                cls._input(prompt),
                config=config,
                context=context,
                stream_mode="values",
            )
            async for state in stream:
                yield cast("AgentResult", state)
