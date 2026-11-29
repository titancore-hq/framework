"""Resolve native services for agent construction.

Keep the standard bootstrap usable without the optional AI dependencies.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titanspan.container import Provider, Scope, provide
from titanspan.container.injection import current_scope

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from langgraph.checkpoint.base import BaseCheckpointSaver
    from langgraph.store.base import BaseStore


class AgentServices:
    """Select the native services requested by an agent declaration.

    Dishka owns the shared dependencies and their lifetime.
    """

    async def model(
        self, override: str | BaseChatModel | None
    ) -> str | BaseChatModel:
        """Use a native override or the application's shared chat model.

        LangChain interprets native model identifiers.
        """
        # Keep optional integrations unloaded until agent execution.
        from langchain_core.language_models import (  # noqa: PLC0415
            BaseChatModel,
        )

        return (
            override
            if override is not None
            else await current_scope().make(BaseChatModel)
        )

    async def memory(self) -> BaseStore:
        """Resolve the configured native store.

        The application prepares the PostgreSQL schema.
        """
        # Keep optional integrations unloaded until agent execution.
        from langgraph.store.postgres.aio import (  # noqa: PLC0415
            AsyncPostgresStore,
        )

        return await current_scope().make(AsyncPostgresStore)

    async def checkpointer(self) -> BaseCheckpointSaver[str]:
        """Resolve the configured checkpoint saver.

        The application provides isolated Redis infrastructure.
        """
        # Keep optional integrations unloaded until agent execution.
        from langgraph.checkpoint.redis.aio import (  # noqa: PLC0415
            AsyncRedisSaver,
        )

        return await current_scope().make(AsyncRedisSaver)


class AgentProvider(Provider):
    """Register the agent's native service access in the application.

    The registration opens no connections.
    """

    @provide(scope=Scope.APP)
    def services(self) -> AgentServices:
        """Provide stateless access to the active scope.

        Resolution stays local to each invocation.
        """
        return AgentServices()
