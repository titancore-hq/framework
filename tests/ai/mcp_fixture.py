"""Serve a deterministic MCP tool for the integration smoke test.

The test runs this trusted fixture as a local process.
"""

from mcp.server.fastmcp import FastMCP

server = FastMCP("titanspan-smoke")


@server.tool()
def greeting(name: str) -> str:
    """Return a greeting for a supplied name.

    Args:
        name: Name to include in the greeting.

    Returns:
        Greeting text from the local server.
    """
    return f"Hello, {name}"


if __name__ == "__main__":
    server.run()
