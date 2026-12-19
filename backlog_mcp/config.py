"""Dynamically build source registry from environment variables.

Pattern — declare a new Backlog space by adding three env vars:
  BACKLOG_API_KEY_<NAME>=...
  BACKLOG_HOST_<NAME>=...
  PROJECT_KEY_<NAME>=...

<NAME> becomes the source identifier (lowercased). Any number of spaces.
Set DEFAULT_SOURCE=<name> to control which source is used when source="" is passed.
"""

import logging
import os
import re
import tempfile
from dotenv import load_dotenv

from .structures.backlog_api_config import BacklogApiConfig, read_backlog_api_config
from .structures.file_type_config import FileTypeConfig, read_file_type_config
from .structures.issue_field import IssueField, read_issue_fields
from .structures.server_config import ServerConfig, read_server_config
from .structures.source import Source

load_dotenv()

# The facts and settings in configs/, read once at startup.
SERVER_CONFIG: ServerConfig = read_server_config()
BACKLOG_API_CONFIG: BacklogApiConfig = read_backlog_api_config()
FILE_TYPE_CONFIG: FileTypeConfig = read_file_type_config()
ISSUE_FIELDS: dict[str, IssueField] = read_issue_fields()


def _build_sources() -> dict[str, Source]:
    """Collect every Backlog space declared in the environment.

    Output:
        {source name: Source} for each BACKLOG_API_KEY_<NAME> that has a
        non-empty value and a BACKLOG_HOST_<NAME>. Names are lower-cased.
    """
    sources: dict[str, Source] = {}
    for key, val in os.environ.items():
        m = re.match(r"^BACKLOG_API_KEY_([A-Z0-9_]+)$", key)
        if m and val.strip():
            suffix = m.group(1)
            name = suffix.lower()
            host = os.environ.get(f"BACKLOG_HOST_{suffix}", "").strip()
            project_key = os.environ.get(f"PROJECT_KEY_{suffix}", "").strip()
            if host:
                source = Source()
                source.set_name(name)
                source.set_api_key(val.strip())
                source.set_host(host)
                source.set_project_key(project_key)
                source.set_base_url(BACKLOG_API_CONFIG.make_base_url(host))
                sources[name] = source
    return sources


# Configured spaces by source name.
SOURCES: dict[str, Source] = _build_sources()
# Source used when a tool gets source=''. DEFAULT_SOURCE from .env, else the
# first configured source, else '' (no sources configured).
DEFAULT_SOURCE: str = os.environ.get("DEFAULT_SOURCE", next(iter(SOURCES), "")).lower()


# ── Local file handling ──────────────────────────────────────────────────────
# See backlog_mcp/stash.py. Every value can be overridden from .env.

def _float_env(name: str, default: float) -> float:
    """Read a numeric setting from the environment.

    A value that is not a number is a configuration typo: the server still
    starts with the default, but says so on stderr (stdout carries the MCP
    protocol) instead of ignoring it silently.

    Input:
        name: Environment variable name.
        default: Value used when the variable is unset, empty or not a number.
    Output:
        The parsed value, or the default.
    """
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        logging.getLogger(__name__).warning(
            "%s=%r is not a number; using the default %g", name, raw, default)
        return default


def _upload_dirs() -> list[str]:
    """Folders a caller may hand files in from, besides the stash itself.

    BACKLOG_MCP_UPLOAD_DIRS is a os.pathsep-separated list (';' on Windows).
    Default: the folders under home that configs/server_config.json lists.
    """
    raw = os.environ.get("BACKLOG_MCP_UPLOAD_DIRS", "").strip()
    if raw:
        dirs = [os.path.expanduser(d.strip()) for d in raw.split(os.pathsep) if d.strip()]
    else:
        home = os.path.expanduser("~")
        dirs = [os.path.join(home, *parts) for parts in SERVER_CONFIG.get_default_upload_folders()]
    return [d for d in dirs if os.path.isdir(d)]


# Parent folder of the per-process stash folders.
TEMP_ROOT: str = (os.environ.get("BACKLOG_MCP_TEMP_DIR", "").strip()
                  or os.path.join(tempfile.gettempdir(), SERVER_CONFIG.get_temp_folder_name()))
# Largest single file that may be stashed or attached, in megabytes.
MAX_FILE_MB: float = _float_env("BACKLOG_MCP_MAX_FILE_MB", SERVER_CONFIG.get_max_file_megabytes())
# Largest total size of the stash, in megabytes.
STASH_MAX_MB: float = _float_env("BACKLOG_MCP_STASH_MAX_MB", SERVER_CONFIG.get_stash_max_megabytes())
# Existing folders local files may be attached from (the stash is always allowed too).
UPLOAD_DIRS: list[str] = _upload_dirs()
