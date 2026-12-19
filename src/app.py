"""app.py: the FastMCP object every tool registers on, and the server's entry point.

The tool modules import `mcp` from here, and this module never imports them, so there is no import cycle; the package's
__init__.py joins the two.
"""

from mcp.server.fastmcp import FastMCP

from . import config, stash
from .version import __version__

# The server's name, as MCP clients show it.
SERVER_NAME = "Backlog Tools"
# What the instructions say when no source is configured.
NO_SOURCES_TEXT = "no sources configured"
# What separates the sources in the instructions.
SOURCE_SEPARATOR = "; "
# What the server tells Claude when it connects. FastMCP sends it in the initialize handshake.
INSTRUCTIONS_FORMAT = (
    "You have access to Backlog project management tools. "
    "Configured sources: {source_list}. "
    "Default source: '{default_source}'. "
    "Call get_sources to list all available sources at runtime, and "
    "get_project_metadata to learn valid statuses / users / priorities / "
    "milestones / categories / versions / resolutions. "
    "When changing several fields of one issue, pass them all to a single "
    "update_issues call (optionally with comment + mention_user_ids) so the "
    "issue history records one change, not one per field. "
    "Batching: every tool except get_sources accepts `items` — a list of "
    "argument objects, one per call (top-level arguments are shared defaults) — "
    "and returns all results in one response. Use it instead of calling the "
    "same tool repeatedly, e.g. add_comment(items=[{{issue_key, content}}, ...]) "
    "or get_issues(count_only=True, items=[{{status: 'open'}}, {{status: 'closed'}}]). "
    "Files: get_attachments(save=True) and manage_files put files in a local "
    "stash and return handles ('f1'); pass handles or allowlisted local paths "
    "as `attachments` to add_comment / create_issue / update_issues / "
    "manage_wiki_page. To copy a comment with its images: get_comments → "
    "get_attachments(comment_id=..., save=True) → add_comment(attachments=...). "
    "Images pasted into the chat cannot be attached — ask the user to save "
    "them to disk, then find them with manage_files(action='list_dir'). "
    "Always confirm with the user before calling create_issue, update_issues, "
    "add_comment, manage_comment, delete_issue, or any delete/bulk operation."
)


def make_instructions() -> str:
    """Returns what the server tells Claude when it connects: how to use the tools, and the configured sources."""
    source_list = _describe_sources()
    return INSTRUCTIONS_FORMAT.format(source_list=source_list, default_source=config.DEFAULT_SOURCE)


def main() -> None:
    """Runs the MCP server on stdio until the client disconnects, after removing stash folders old runs left."""
    stash.sweep_stale()
    mcp.run()


def _describe_sources() -> str:
    """Returns each configured source as "'name' → host (project: KEY)", or a note that there are none."""
    descriptions = []
    for source_name in config.SOURCES:
        source = config.SOURCES[source_name]
        host = source.get_host()
        project_key = source.get_project_key()
        descriptions.append(f"'{source_name}' → {host} (project: {project_key})")
    if not descriptions:
        return NO_SOURCES_TEXT
    return SOURCE_SEPARATOR.join(descriptions)


#===------------------------------------------------------------------------===#
# Values worked out at import
#===------------------------------------------------------------------------===#

_instructions = make_instructions()
# The MCP server; every tool module registers its tools on it.
mcp = FastMCP(SERVER_NAME, instructions=_instructions)
# FastMCP takes no version, so the server would report the MCP SDK's own version in the initialize handshake.
mcp._mcp_server.version = __version__
