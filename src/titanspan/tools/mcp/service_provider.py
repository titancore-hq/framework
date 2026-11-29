"""Register a native client for trusted MCP servers.

The MCP adapter manages local processes and protocol sessions.
"""

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.sessions import Connection

from titanspan.container import Provider, Scope, provide


class MCPProvider(Provider):
    """Provide a native MCP client for application-owned servers.

    Only trusted configuration can select server commands and URLs.
    """

    def __init__(self, servers: dict[str, Connection]) -> None:
        """Record trusted MCP server settings.

        Args:
            servers: Native connection settings keyed by server name.
        """
        super().__init__()
        self._servers = servers.copy()

    @provide(scope=Scope.APP)
    def mcp_client(self) -> MultiServerMCPClient:
        """Create the configured native client on first use.

        Returns:
            The LangChain MCP client.
        """
        return MultiServerMCPClient(self._servers)
