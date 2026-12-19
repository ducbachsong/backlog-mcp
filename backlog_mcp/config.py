"""config.py: the settings the server reads at startup, from .env and from the files in configs/.

A source is declared by three variables in .env: BACKLOG_API_KEY_<NAME>, BACKLOG_HOST_<NAME> and PROJECT_KEY_<NAME>.
<NAME> in lower case is the source name, and there may be any number of sources. DEFAULT_SOURCE names the source a
tool uses when it is given none. The settings that differ per machine come from .env too, with their defaults in
configs/server_config.json.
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

# The .env variable that holds a source's API key, before the source's name.
API_KEY_VARIABLE_PREFIX = "BACKLOG_API_KEY_"
# How the source's name after a prefix is spelled in .env.
SOURCE_SUFFIX_PATTERN = re.compile(r"[A-Z0-9_]+")
# The .env variable that holds a source's host, before the source's name.
HOST_VARIABLE_PREFIX = "BACKLOG_HOST_"
# The .env variable that holds a source's project key, before the source's name.
PROJECT_KEY_VARIABLE_PREFIX = "PROJECT_KEY_"
# The .env variable that names the default source.
DEFAULT_SOURCE_VARIABLE = "DEFAULT_SOURCE"
# The .env variable that holds the folder the stash folders go in.
TEMP_FOLDER_VARIABLE = "BACKLOG_MCP_TEMP_DIR"
# The .env variable that holds the largest file that may be stashed or uploaded, in megabytes.
MAX_FILE_MEGABYTES_VARIABLE = "BACKLOG_MCP_MAX_FILE_MB"
# The .env variable that holds the most the stash may hold, in megabytes.
STASH_MAX_MEGABYTES_VARIABLE = "BACKLOG_MCP_STASH_MAX_MB"
# The .env variable that lists the folders local files may be uploaded from, separated by os.pathsep.
UPLOAD_FOLDERS_VARIABLE = "BACKLOG_MCP_UPLOAD_DIRS"
# The user's home folder, as os.path.expanduser takes it.
HOME_FOLDER = "~"
# The default source's name when no source is configured.
NO_SOURCE_NAME = ""


def read_sources() -> dict[str, Source]:
    """Returns every source .env declares with an API key and a host, by its source name."""
    sources = {}
    for variable_name in os.environ:
        if not variable_name.startswith(API_KEY_VARIABLE_PREFIX):
            continue
        prefix_length = len(API_KEY_VARIABLE_PREFIX)
        suffix = variable_name[prefix_length:]
        if not SOURCE_SUFFIX_PATTERN.fullmatch(suffix):
            continue
        source = _make_source(suffix)
        if source is not None:
            source_name = source.get_name()
            sources[source_name] = source
    return sources


def read_default_source(sources: dict[str, Source]) -> str:
    """Returns the name of the source a tool uses when it is given none: DEFAULT_SOURCE, else the first source."""
    default_source = _read_variable(DEFAULT_SOURCE_VARIABLE)
    if default_source:
        return default_source.lower()
    source_names = list(sources)
    if source_names:
        return source_names[0]
    return NO_SOURCE_NAME


def read_temp_folder() -> str:
    """Returns the folder the stash folders go in: BACKLOG_MCP_TEMP_DIR, else a folder in the system's temp folder."""
    temp_folder = _read_variable(TEMP_FOLDER_VARIABLE)
    if temp_folder:
        return temp_folder
    system_temp_folder = tempfile.gettempdir()
    temp_folder_name = SERVER_CONFIG.get_temp_folder_name()
    return os.path.join(system_temp_folder, temp_folder_name)


def read_megabytes(variable_name: str, default_megabytes: float) -> float:
    """Returns a size limit in megabytes from .env, or the default when it is not set or not a number."""
    value = _read_variable(variable_name)
    if not value:
        return default_megabytes
    try:
        return float(value)
    except ValueError:
        # A typo should not stop the server, but it should not pass unseen either; the warning goes to stderr, because
        # stdout carries the MCP protocol.
        logger = logging.getLogger(__name__)
        logger.warning("%s=%r is not a number; using the default %g", variable_name, value, default_megabytes)
        return default_megabytes


def read_upload_folders() -> list[str]:
    """Returns the existing folders local files may be uploaded from: BACKLOG_MCP_UPLOAD_DIRS, else the defaults."""
    value = _read_variable(UPLOAD_FOLDERS_VARIABLE)
    if value:
        folders = _split_folders(value)
    else:
        folders = _make_default_upload_folders()
    existing_folders = []
    for folder in folders:
        if os.path.isdir(folder):
            existing_folders.append(folder)
    return existing_folders


def _make_source(suffix: str) -> Source | None:
    """Returns the source whose .env variables end in the suffix, or None when it lacks an API key or a host."""
    api_key_variable = API_KEY_VARIABLE_PREFIX + suffix
    api_key = _read_variable(api_key_variable)
    host_variable = HOST_VARIABLE_PREFIX + suffix
    host = _read_variable(host_variable)
    if not api_key or not host:
        return None
    project_key_variable = PROJECT_KEY_VARIABLE_PREFIX + suffix
    project_key = _read_variable(project_key_variable)
    base_url = BACKLOG_API_CONFIG.make_base_url(host)
    source_name = suffix.lower()
    source = Source()
    source.set_name(source_name)
    source.set_api_key(api_key)
    source.set_host(host)
    source.set_project_key(project_key)
    source.set_base_url(base_url)
    return source


def _read_variable(variable_name: str) -> str:
    """Returns a .env variable's value without spaces around it, or empty text when it is not set."""
    value = os.environ.get(variable_name, "")
    return value.strip()


def _split_folders(value: str) -> list[str]:
    """Returns the folders of an os.pathsep-separated list, with '~' expanded."""
    folders = []
    parts = value.split(os.pathsep)
    for part in parts:
        folder = part.strip()
        if folder:
            expanded_folder = os.path.expanduser(folder)
            folders.append(expanded_folder)
    return folders


def _make_default_upload_folders() -> list[str]:
    """Returns the default upload folders of configs/server_config.json, under the user's home folder."""
    home_folder = os.path.expanduser(HOME_FOLDER)
    folders = []
    default_upload_folders = SERVER_CONFIG.get_default_upload_folders()
    for path_parts in default_upload_folders:
        folder = os.path.join(home_folder, *path_parts)
        folders.append(folder)
    return folders


#===------------------------------------------------------------------------===#
# Values worked out at import
#===------------------------------------------------------------------------===#

load_dotenv()

# The facts and settings in configs/.
SERVER_CONFIG: ServerConfig = read_server_config()
BACKLOG_API_CONFIG: BacklogApiConfig = read_backlog_api_config()
FILE_TYPE_CONFIG: FileTypeConfig = read_file_type_config()
ISSUE_FIELDS: dict[str, IssueField] = read_issue_fields()

# The configured sources, by source name.
SOURCES: dict[str, Source] = read_sources()
# The source a tool uses when it is given none; empty when no source is configured.
DEFAULT_SOURCE: str = read_default_source(SOURCES)
# The folder the stash folders of every run go in.
TEMP_FOLDER: str = read_temp_folder()
_default_max_file_megabytes = SERVER_CONFIG.get_max_file_megabytes()
# The largest file that may be stashed or uploaded, in megabytes.
MAX_FILE_MEGABYTES: float = read_megabytes(MAX_FILE_MEGABYTES_VARIABLE, _default_max_file_megabytes)
_default_stash_max_megabytes = SERVER_CONFIG.get_stash_max_megabytes()
# The most the stash may hold, in megabytes.
STASH_MAX_MEGABYTES: float = read_megabytes(STASH_MAX_MEGABYTES_VARIABLE, _default_stash_max_megabytes)
# The existing folders local files may be uploaded from; the stash folder is always allowed too.
UPLOAD_FOLDERS: list[str] = read_upload_folders()
