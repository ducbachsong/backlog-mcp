"""__init__.py: the Backlog MCP server; importing it registers every tool.

Its modules, each importing only the ones before it: version, the server's version; config_files, reading configs/;
json_names, the JSON keys and values; structures/, the things the server holds; config, the settings from .env and
configs/; api/, the HTTP layer to Backlog; stash, the folder that holds files between tool calls; issue_keys, the
issue key check; issue_fields, the ticket fields a write sends; attachment_upload, uploading stashed files; batch, the
`items` batch mode every tool gets; app, the FastMCP object; tools/, the MCP tools.
"""

from .version import __version__
from .app import main, mcp
from . import tools  # noqa: F401  (importing the tools registers them on mcp)

__all__ = ["mcp", "main", "__version__"]
