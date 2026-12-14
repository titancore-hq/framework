"""Compose ordered durable steps over native graph execution.

The graph engine owns synchronous thread dispatch, async work, and checkpoints.
"""

import inspect
from collections.abc import (
    AsyncGenerator,
    AsyncIterable,
    AsyncIterator,
    Awaitable,
    Callable,
    Hashable,
    Iterable,
    Mapping,
    Sequence,
)
from contextlib import aclosing
from functools import partial
from typing import Any, Protocol, Self, cast

from langchain_core.runnables import RunnableConfig

# The native package currently omits its typing marker from this distribution.
from langgraph.graph import END  # pyright: ignore[reportMissingTypeStubs]
from langgraph.graph.state import (  # pyright: ignore[reportMissingTypeStubs]
    CompiledStateGraph,
    StateGraph,
)

from titancore.ai.checkpoints.configuration import thread_config
from titancore.ai.exceptions import (
    EMPTY_WORKFLOW_MESSAGE,
    FROZEN_WORKFLOW_MESSAGE,
    MISSING_THREAD_MESSAGE,
    AIError,
)
from titancore.ai.processing.batch import map_batches
from titancore.ai.resources import Resources
from titancore.ai.workflows.state import WorkflowState
from titancore.contracts.ai.types import WorkflowStep
from titancore.contracts.ai.workflow import Workflow as WorkflowContract

# Native state schemas use runtime TypedDict introspection. Keep that dynamic
# typing at this boundary while preserving StateT on the public adapter.
type _CompiledGraph = CompiledStateGraph[Any, None, Any, Any]


class _InvocableGraph(Protocol):
    """Invocation subset of the native compiled graph used here.

    The native overloads stay behind this narrow protocol boundary.
    """

    def ainvoke(
        self, data: object, config: object = None, **kwargs: object
    ) -> Awaitable[object]:
        """Run the graph once with durable execution.

        Args:
            data: Graph input state or resume command.
            config: Runnable configuration for this invocation.
            kwargs: Native execution options such as durability.

        Returns:
            The resulting graph state output.
        """
        ...


class _Builder(Protocol):
    """Compile-step subset of the native graph builder used here.

    The native compile overload stays behind this narrow boundary.
    """

    def compile(
        self,
        *,
        checkpointer: object = None,
        interrupt_before: Sequence[str] | None = None,
    ) -> _CompiledGraph:
        """Compile the assembled graph into an executable graph.

        Args:
            checkpointer: Durable checkpoint saver for thread state.
            interrupt_before: Nodes to pause before executing.

        Returns:
            The compiled executable graph.
        """
        ...


class Workflow[StateT](WorkflowContract[StateT]):
    """Build a linear state graph and resume saved execution by thread.

    Builders must be assembled before their first execution.
    """

    def __init__(
        self, name: str, schema: type[StateT], resources: Resources
    ) -> None:
        """Configure a named workflow over an application state schema.

        Args:
            name: Stable workflow identity within this application.
            schema: Application TypedDict state definition.
            resources: Existing application services and execution adapters.
        """
        self._name = name
        self._builder = StateGraph[Any, None, Any, Any](schema)
        self._resources = resources
        self._last: str | None = None
        self._has_nodes = False
        self._explicit = False
        self._pause: list[str] = []
        self._compiled: _CompiledGraph | None = None

    def step(self, name: str, action: WorkflowStep[StateT]) -> Self:
        """Append a state transformation to the native graph.

        Args:
            name: Stable step identifier.
            action: Sync or async callback returning state updates.

        Returns:
            This workflow builder.
        """
        self._ensure_mutable()
        if self._explicit:
            message = "Use node and connect for an explicitly routed workflow."
            raise AIError(message)
        self._add_node(name, action)
        if self._last is None:
            self._builder.set_entry_point(name)
        else:
            self._builder.add_edge(self._last, name)
        self._last = name
        return self

    def node(self, name: str, action: WorkflowStep[StateT]) -> Self:
        """Declare an application node for an explicitly connected graph.

        Args:
            name: Stable node identifier.
            action: Sync or async state transformation.

        Returns:
            This workflow builder.
        """
        self._graph_mode()
        self._add_node(name, action)
        return self

    def start_at(self, name: str) -> Self:
        """Select the first node in an explicitly connected graph.

        Args:
            name: Entry node identifier.

        Returns:
            This workflow builder.
        """
        self._graph_mode()
        self._builder.set_entry_point(name)
        return self

    def connect(self, source: str | Sequence[str], target: str) -> Self:
        """Connect nodes with native fan-out or joined fan-in semantics.

        Args:
            source: Source node or nodes that must all complete.
            target: Destination node identifier.

        Returns:
            This workflow builder.
        """
        self._graph_mode()
        origin = source if isinstance(source, str) else list(source)
        self._builder.add_edge(origin, target)
        return self

    def branch(
        self,
        source: str,
        condition: Callable[[StateT], str | Awaitable[str]],
        paths: Mapping[str, str | None],
    ) -> Self:
        """Delegate conditional routing to the existing graph engine.

        Args:
            source: Node whose result selects the next path.
            condition: Sync or async route label selector.
            paths: Route labels mapped to nodes or None to finish.

        Returns:
            This workflow builder.
        """
        self._graph_mode()
        destinations: dict[Hashable, str] = {
            key: value if value is not None else END
            for key, value in paths.items()
        }
        self._builder.add_conditional_edges(
            source, cast("Any", condition), destinations
        )
        return self

    def finish_at(self, name: str) -> Self:
        """Mark a terminal node in an explicitly connected graph.

        Args:
            name: Node after which execution finishes.

        Returns:
            This workflow builder.
        """
        self._graph_mode()
        self._builder.set_finish_point(name)
        return self

    def parallel_step(
        self,
        name: str,
        action: Callable[[StateT], StateT],
        *,
        driver: str = "process",
    ) -> Self:
        """Run a synchronous data step through the existing parallel service.

        Args:
            name: Stable workflow step identifier.
            action: Picklable callback receiving only serializable state.
            driver: Process for CPU work or thread for blocking I/O.

        Returns:
            This workflow builder.
        """
        if inspect.iscoroutinefunction(action):
            message = "Parallel workflow steps require synchronous callbacks."
            raise AIError(message)

        async def execute(state: StateT) -> StateT:
            """Submit application data without transferring live resources.

            Args:
                state: Serializable workflow state.

            Returns:
                Updates computed by the selected native worker.
            """
            worker = self._resources.parallel.driver(driver)
            return (await worker.run([partial(action, state)]))[0]

        return self.step(name, execute)

    async def map(
        self,
        runs: Iterable[tuple[str, StateT]] | AsyncIterable[tuple[str, StateT]],
    ) -> AsyncIterator[tuple[str, StateT]]:
        """Run a lazy collection of independent durable workflow threads.

        Args:
            runs: Thread identifiers paired with their initial state.

        Yields:
            Thread identifiers paired with their resulting state.
        """

        async def execute(item: tuple[str, StateT]) -> tuple[str, StateT]:
            """Run one independent checkpointed workflow thread.

            Args:
                item: Thread identifier and input state.

            Returns:
                Thread identifier and resulting state.
            """
            thread_id, data = item
            return thread_id, await self.run(data, thread_id=thread_id)

        async for result in map_batches(
            runs,
            execute,
            self._resources.concurrency,
            self._resources.models.limit,
        ):
            yield result

    async def batch(self, runs: Mapping[str, StateT]) -> dict[str, StateT]:
        """Collect bounded workflow processing while preserving thread names.

        Args:
            runs: Independent thread identifiers and initial state.

        Returns:
            Results keyed by their execution thread.
        """
        return {key: value async for key, value in self.map(runs.items())}

    def pause_before(self, *names: str) -> Self:
        """Pause before selected steps using native interrupt checkpoints.

        Args:
            names: Stable identifiers of steps requiring a pause.

        Returns:
            This workflow builder.
        """
        self._ensure_mutable()
        self._pause.extend(names)
        return self

    async def run(self, data: StateT, *, thread_id: str) -> StateT:
        """Start a saved run with application state.

        Args:
            data: Initial state or updates for a new run.
            thread_id: Stable application-owned execution identifier.

        Returns:
            State reached before completion or a configured pause.
        """
        graph = await self._graph()
        # Synchronous durability commits each checkpoint before later work.
        # The native overload leaves its optional Command generic unspecified.
        invoke = cast("_InvocableGraph", graph).ainvoke
        result = await invoke(
            cast("dict[str, object]", data),
            self._config(thread_id),
            durability="sync",
        )
        self._resources.logger.info(
            "AI workflow advanced.", context={"workflow": self._name}
        )
        return cast("StateT", result)

    async def resume(self, *, thread_id: str) -> StateT:
        """Resume a saved thread without restarting completed steps.

        Args:
            thread_id: Previously started execution identifier.

        Returns:
            State reached by the resumed execution.
        """
        state = await self.state(thread_id=thread_id)
        if state.values is None:
            raise AIError(MISSING_THREAD_MESSAGE)
        graph = await self._graph()
        # The native overload leaves its optional Command generic unspecified.
        invoke = cast("_InvocableGraph", graph).ainvoke
        result = await invoke(None, self._config(thread_id), durability="sync")
        self._resources.logger.info(
            "AI workflow advanced.", context={"workflow": self._name}
        )
        return cast("StateT", result)

    async def forget(self, *, thread_id: str) -> None:
        """Delete this workflow's selected durable thread.

        Args:
            thread_id: Authorized application-owned execution identifier.

        Notes:
            Stop active executions before deleting their checkpoints.
        """
        saver = await self._resources.checkpoints.get()
        config = self._config(thread_id)
        await saver.adelete_thread(
            str(config.get("configurable", {})["thread_id"])
        )

    async def state(self, *, thread_id: str) -> WorkflowState[StateT]:
        """Read a checkpoint projection without exposing engine state objects.

        Args:
            thread_id: Application-owned execution identifier.

        Returns:
            Saved application fields and pending step names.
        """
        graph = await self._graph()
        saved = await graph.aget_state(self._config(thread_id))
        values = cast("StateT", saved.values) if saved.created_at else None
        return WorkflowState(values=values, pending=saved.next)

    async def stream(
        self, data: StateT, *, thread_id: str
    ) -> AsyncIterator[tuple[str, StateT]]:
        """Yield application state updates as durable nodes complete.

        Args:
            data: Initial application state.
            thread_id: Stable execution identifier.

        Yields:
            Node identifiers and their application state updates.
        """
        config = self._config(thread_id)
        graph = await self._graph()
        chunks = cast(
            "AsyncGenerator[dict[str, StateT], None]",
            graph.astream(  # pyright: ignore[reportUnknownMemberType]
                data, config, stream_mode="updates", durability="sync"
            ),
        )
        async with aclosing(chunks):
            async for update in chunks:
                for name, values in update.items():
                    if name != "__interrupt__":
                        yield name, values

    async def events(
        self, data: StateT, *, thread_id: str
    ) -> AsyncGenerator[dict[str, object], None]:
        """Yield explicit application events from running workflow steps.

        Args:
            data: Initial application state.
            thread_id: Stable execution identifier.

        Yields:
            Public events published by application callbacks through emit.
        """
        config = self._config(thread_id)
        graph = await self._graph()
        events = cast(
            "AsyncGenerator[dict[str, object], None]",
            graph.astream(  # pyright: ignore[reportUnknownMemberType]
                data, config, stream_mode="custom", durability="sync"
            ),
        )
        async with aclosing(events):
            async for event in events:
                yield event

    async def _graph(
        self,
    ) -> _CompiledGraph:
        """Compile the native graph once and reject closed checkpoint owners.

        Returns:
            Native execution graph for this adapter.
        """
        if not self._has_nodes:
            raise AIError(EMPTY_WORKFLOW_MESSAGE)
        self._resources.ensure_open()
        saver = await self._resources.checkpoints.get()
        if self._compiled is None:
            if self._last is not None:
                self._builder.set_finish_point(self._last)
            builder = cast("_Builder", self._builder)
            self._compiled = builder.compile(
                checkpointer=saver, interrupt_before=self._pause
            )
        return self._compiled

    def _add_node(self, name: str, action: WorkflowStep[StateT]) -> None:
        """Keep native callback adaptation in one registration boundary.

        Args:
            name: Stable node identifier.
            action: Application state transformation.
        """
        self._builder.add_node(  # pyright: ignore[reportUnknownMemberType]
            name, cast("Any", action)
        )
        self._has_nodes = True

    def _graph_mode(self) -> None:
        """Select explicit routing without mixing automatic linear edges.

        Native graph validation retains topology and reachability ownership.
        """
        self._ensure_mutable()
        if self._last is not None:
            message = "Explicit routing cannot be mixed with linear steps."
            raise AIError(message)
        self._explicit = True

    def _config(self, thread_id: str) -> RunnableConfig:
        """Scope checkpoint identity to this workflow and application.

        Args:
            thread_id: Caller-provided execution identifier.

        Returns:
            Native checkpoint configuration.
        """
        return thread_config("workflow", self._name, thread_id)

    def _ensure_mutable(self) -> None:
        """Reject graph edits after its executable has been compiled.

        Native checkpoint identities depend on stable step definitions.
        """
        self._resources.ensure_open()
        if self._compiled is not None:
            raise AIError(FROZEN_WORKFLOW_MESSAGE)


__all__ = ["Workflow"]
