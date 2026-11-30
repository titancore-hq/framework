"""Define configured MCP server access through native LangChain adapters.

Applications select trusted servers before model invocation.
"""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from titanspan.contracts.tools import Tool


@runtime_checkable
class MCPServer(Protocol):
    """Describe an already configured MCP server connection.

    The protocol accepts no server URL or executable from request data.
    """

    async def tools(self) -> Sequence[Tool]:
        """Return native tools exposed by this trusted MCP server.

        Returns:
            Tools validated by the configured MCP client adapter.
        """
        ...


__all__ = ["MCPServer"]
