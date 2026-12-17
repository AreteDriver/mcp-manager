"""A local MCP demo server with one deterministic, read-only tool."""

from mcp.server.mcpserver import MCPServer

app: MCPServer[None] = MCPServer("demo")


@app.tool(name="demo_status", description="Return the demo status.")
def demo_status() -> str:
    """Return the same status in every client."""
    return "MCP demo OK"


if __name__ == "__main__":
    app.run(transport="stdio")
