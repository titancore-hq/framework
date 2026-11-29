"""Expose trusted MCP connections.

Applications select these integrations when registering providers.
"""

from titanspan.tools.mcp.service_provider import MCPProvider

__all__ = ["MCPProvider"]
