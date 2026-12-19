"""server.py: starts the Backlog MCP server on stdio.

The server itself is the backlog_mcp package: its __init__.py lists the modules, and backlog_mcp/tools/ holds the
tools. This file stays at the repository's root because Claude Desktop configs start the server by this path.
"""

from backlog_mcp import main, mcp  # noqa: F401  (MCP tooling looks for `mcp` in this file)

if __name__ == "__main__":
    main()
