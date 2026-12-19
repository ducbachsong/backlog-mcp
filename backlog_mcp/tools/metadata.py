"""metadata.py: the tools that list the configured sources and a project's metadata lists."""

from .. import api, config
from ..api import USE_DEFAULT_SOURCE
from ..api.endpoints import MYSELF_ENDPOINT, PROJECTS_ENDPOINT
from ..app import mcp
from ..batch import batch_in_parallel
from ..json_names import (
    ALL_TEXT, ARCHIVED_KEY, DEFAULT_KEY, ERROR_KEY, HOST_KEY, MYSELF_TEXT, PROJECT_KEY_KEY, PROJECTS_TEXT,
    SERVER_VERSION_KEY, SOURCES_KEY, TRUE_TEXT,
)
from ..version import __version__

# What separates the kinds asked for.
KIND_SEPARATOR = ","


@mcp.tool()
def get_sources() -> dict:
    """List all configured Backlog sources (spaces) available in this server.
    Use the returned source names as the 'source' argument in other tools.

    Args:
        (none)

    Returns:
        dict: {'server_version': this MCP server's version,
               'default': source name used when source='',
               'sources': {name: {'host', 'projectKey'}}}
    """
    sources_json = {}
    for source_name in config.SOURCES:
        source = config.SOURCES[source_name]
        sources_json[source_name] = {HOST_KEY: source.get_host(), PROJECT_KEY_KEY: source.get_project_key()}
    return {SERVER_VERSION_KEY: __version__, DEFAULT_KEY: config.DEFAULT_SOURCE, SOURCES_KEY: sources_json}


@mcp.tool()
@batch_in_parallel
def get_project_metadata(source: str = USE_DEFAULT_SOURCE, kinds: str = ALL_TEXT, include_archived: bool = False) -> dict:
    """Get the project's lookup lists — statuses, members, priorities, and more.
    Call this before creating or updating issues to learn the valid values.
    Results are cached per server run, so asking for 'all' is cheap.

    Args:
        source: Source name from get_sources. Empty = default source.
        kinds: Comma-separated list of what to fetch, or 'all' for the project
               plus every list below. Valid values:
                 project       — project info (id, name, projectKey)
                 statuses      — 状態: Open / In Progress / Resolved / Closed / custom
                 users         — 担当者 candidates: project members with ids
                 issue_types   — 種別: Bug / Task / ...
                 categories    — カテゴリー
                 milestones    — マイルストーン (same list as versions)
                 versions      — 発生バージョン
                 priorities    — 優先度: High / Normal / Low
                 resolutions   — 完了理由: Fixed / Won't Fix / Duplicate / ...
                 custom_fields — custom fields defined on the project
               Two extras are space-level, so they are never part of 'all':
                 projects      — every project the API key can see
                 myself        — the authenticated user's own profile
        include_archived: Only affects kinds='projects'. True includes archived projects.

    Returns:
        dict: requested kind → its value. Lists of {'id', 'name', ...} for the
        lookup kinds, a single dict for 'project' and 'myself'. An unresolvable
        kind is reported as {'error': ...} under its own key instead of failing
        the whole call.
    """
    wanted_kinds = _list_wanted_kinds(kinds)
    metadata_json = {}
    for metadata_kind in wanted_kinds:
        try:
            metadata_json[metadata_kind] = _read_kind(source, metadata_kind, include_archived)
        except Exception as error:
            # A kind that fails is reported under its own key, and the other kinds go on.
            message = api.scrub_secrets(error)
            metadata_json[metadata_kind] = {ERROR_KEY: message}
    return metadata_json


def _list_wanted_kinds(kinds: str) -> list[str]:
    """Returns the kinds a comma-separated list asks for, with 'all' standing for every metadata kind."""
    wanted_kinds = []
    kinds_text = kinds or ALL_TEXT
    parts = kinds_text.split(KIND_SEPARATOR)
    for part in parts:
        kind = part.strip()
        if kind:
            wanted_kinds.append(kind)
    if ALL_TEXT not in wanted_kinds:
        return wanted_kinds
    # 'all' comes first, in the order of backlog_api_config.json; the kinds outside it that were also asked for follow.
    metadata_endpoints = config.BACKLOG_API_CONFIG.get_metadata_endpoints()
    all_kinds = list(metadata_endpoints)
    for kind in wanted_kinds:
        if kind not in all_kinds and kind != ALL_TEXT:
            all_kinds.append(kind)
    return all_kinds


def _read_kind(source: str, metadata_kind: str, include_archived: bool):
    """Returns one kind's value: every project, the API user's profile, or a metadata list."""
    if metadata_kind == PROJECTS_TEXT:
        return _read_projects(source, include_archived)
    if metadata_kind == MYSELF_TEXT:
        return api.get(source, MYSELF_ENDPOINT)
    return api.read_metadata(source, metadata_kind)


def _read_projects(source: str, include_archived: bool) -> list:
    """Returns every project the API key can see, the archived ones too when asked."""
    parameters = None
    if include_archived:
        parameters = {ARCHIVED_KEY: TRUE_TEXT}
    return api.get(source, PROJECTS_ENDPOINT, parameters)
