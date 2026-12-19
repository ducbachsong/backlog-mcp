"""metadata.py: a project's metadata lists, their cache, and finding an option's id from its name.

The tools take a ticket field's value as a name or as an id alike; this module is what makes that work. The lists are
read once for each source and kept for the life of the server.
"""

import functools
import threading
from typing import Any, Callable, Hashable, Optional

from .. import config
from ..json_names import ID_KEY, NAME_KEY, PROJECT_KIND_KEY, USERS_KIND_KEY
from ..structures.error import NOTHING_MATCHES, SEVERAL_MATCH, UNKNOWN_VALUE, Error
from .http import get
from .sources import read_project_key, resolve_source_name

# The id a search filter gets when no option matches its name, so the search finds nothing rather than everything.
NO_MATCH_ID = "-1"
# What separates the names of a field that takes several values.
VALUE_SEPARATOR = ","

# The cache is shared by the threads of batch mode and of run_in_parallel, so every access holds _metadata_lock.
# Callers treat cached values as read-only.
_metadata_cache: dict[Hashable, Any] = {}
_metadata_lock = threading.Lock()
# One lock for each cache key, held while that key is read from Backlog.
_read_locks: dict[Hashable, threading.Lock] = {}


def read_metadata(source_name: str, metadata_kind: str) -> Any:
    """Returns one kind of a project's metadata: a list of {id, name, ...}, or a dict for the project itself."""
    metadata_endpoints = config.BACKLOG_API_CONFIG.get_metadata_endpoints()
    if metadata_kind not in metadata_endpoints:
        metadata_kinds = list(metadata_endpoints)
        raise Error(UNKNOWN_VALUE, f"kind {metadata_kind!r}", f"valid: {metadata_kinds}")
    # The key uses the resolved name, so '' and the default source's name share an entry.
    resolved_name = resolve_source_name(source_name)
    cache_key = (metadata_kind, resolved_name)
    endpoint_pattern = metadata_endpoints[metadata_kind]
    read_from_backlog = functools.partial(_read_metadata_from_backlog, source_name, endpoint_pattern)
    return read_cached_metadata(cache_key, read_from_backlog)


def read_cached_metadata(cache_key: Hashable, read_from_backlog: Callable[[], Any]) -> Any:
    """Returns the cached value of a key, reading it from Backlog the first time; the value must not be changed."""
    # Threads that miss the same key together wait for the first one's read instead of each sending a request:
    # batch mode can start dozens at once, which would trip Backlog's rate limit. Reads of different keys run at once.
    with _metadata_lock:
        if cache_key in _metadata_cache:
            return _metadata_cache[cache_key]
        new_lock = threading.Lock()
        read_lock = _read_locks.setdefault(cache_key, new_lock)
    with read_lock:
        with _metadata_lock:
            if cache_key in _metadata_cache:
                return _metadata_cache[cache_key]
        value = read_from_backlog()
        with _metadata_lock:
            _metadata_cache[cache_key] = value
        return value


def clear_metadata_cache() -> None:
    """Forgets every cached list, so lookups after a change to the project's settings see the change."""
    with _metadata_lock:
        _metadata_cache.clear()


def read_project_id(source_name: str) -> int:
    """Returns the id of the project a source works in."""
    project_json = read_metadata(source_name, PROJECT_KIND_KEY)
    return project_json[ID_KEY]


def find_field_id(source_name: str, field_name: str, value: str) -> int:
    """Returns the id of the option a ticket field's value names; a number is taken as an id as it is."""
    value_text = str(value)
    stripped_value = value_text.strip()
    if stripped_value.isdigit():
        return int(stripped_value)
    metadata_kind = _find_metadata_kind(field_name)
    options = read_metadata(source_name, metadata_kind)
    # An exact name wins, then a part of a name, so both 'Closed' and 'clos' work. The id is written to a ticket, so a
    # name that matches several options is refused rather than guessed.
    matches = _find_exact_matches(options, stripped_value)
    if not matches:
        matches = _find_partial_matches(options, stripped_value)
    if not matches:
        option_names = _list_option_names(options)
        raise Error(NOTHING_MATCHES, f"{field_name} {stripped_value!r}", f"available: {option_names}")
    if len(matches) > 1:
        candidates = _list_candidates(matches)
        raise Error(SEVERAL_MATCH, f"{field_name} {stripped_value!r}", f"candidates: {candidates}")
    match_json = matches[0]
    match_id = match_json[ID_KEY]
    return int(match_id)


def find_field_ids(source_name: str, field_name: str, value: str) -> list[int]:
    """Returns the ids of the options a comma-separated value names, in its order, for a field with several values."""
    value_text = str(value)
    names = _split_values(value_text)
    ids = []
    for name in names:
        option_id = find_field_id(source_name, field_name, name)
        ids.append(option_id)
    return ids


def find_user_ids(source_name: str, name: str) -> Optional[list]:
    """Returns the ids of the project members whose name holds the text, for a search filter; None for no filter."""
    return find_option_ids(source_name, USERS_KIND_KEY, name)


def find_option_ids(source_name: str, metadata_kind: str, name: str) -> Optional[list]:
    """Returns the ids of the options whose name holds the text, for a search filter; None for no filter."""
    if not name:
        return None
    options = read_metadata(source_name, metadata_kind)
    matches = _find_partial_matches(options, name)
    if not matches:
        return [NO_MATCH_ID]
    ids = []
    for match_json in matches:
        match_id = match_json[ID_KEY]
        id_text = str(match_id)
        ids.append(id_text)
    return ids


def _read_metadata_from_backlog(source_name: str, endpoint_pattern: str) -> Any:
    """Returns the JSON of a metadata endpoint, with the source's project key put into it."""
    project_key = read_project_key(source_name)
    endpoint = endpoint_pattern.format(project_key=project_key)
    return get(source_name, endpoint)


def _find_metadata_kind(field_name: str) -> str:
    """Returns the metadata kind a ticket field's names are looked up in; a field without one raises an error."""
    issue_field = config.ISSUE_FIELDS.get(field_name)
    if issue_field is None or issue_field.get_metadata_kind() is None:
        named_fields = _list_named_fields()
        raise Error(UNKNOWN_VALUE, f"field {field_name!r}", f"valid: {named_fields}")
    return issue_field.get_metadata_kind()


def _list_named_fields() -> list[str]:
    """Returns the ticket fields whose values are looked up by name."""
    named_fields = []
    for field_name in config.ISSUE_FIELDS:
        issue_field = config.ISSUE_FIELDS[field_name]
        if issue_field.get_metadata_kind():
            named_fields.append(field_name)
    return named_fields


def _find_exact_matches(options: list, name: str) -> list:
    """Returns the options whose name is the given name, whatever the case."""
    lower_name = name.lower()
    matches = []
    for option_json in options:
        option_name = _read_lower_name(option_json)
        if option_name == lower_name:
            matches.append(option_json)
    return matches


def _find_partial_matches(options: list, name: str) -> list:
    """Returns the options whose name holds the given text, whatever the case."""
    lower_name = name.lower()
    matches = []
    for option_json in options:
        option_name = _read_lower_name(option_json)
        if lower_name in option_name:
            matches.append(option_json)
    return matches


def _read_lower_name(option_json: dict) -> str:
    """Returns an option's name in lower case, or empty text when it has none."""
    option_name = option_json.get(NAME_KEY) or ""
    return option_name.lower()


def _list_option_names(options: list) -> list:
    """Returns the options' names, for an error to list."""
    option_names = []
    for option_json in options:
        option_name = option_json.get(NAME_KEY)
        option_names.append(option_name)
    return option_names


def _list_candidates(matches: list) -> list[str]:
    """Returns each matching option as 'name (id N)', for an error to list."""
    candidates = []
    for match_json in matches:
        match_name = match_json.get(NAME_KEY)
        match_id = match_json[ID_KEY]
        candidates.append(f"{match_name} (id {match_id})")
    return candidates


def _split_values(value: str) -> list[str]:
    """Returns the names of a comma-separated value, without spaces around them or empty ones."""
    names = []
    parts = value.split(VALUE_SEPARATOR)
    for part in parts:
        name = part.strip()
        if name:
            names.append(name)
    return names
