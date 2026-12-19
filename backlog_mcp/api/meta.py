"""Project metadata: the lookup lists, their cache, and name -> id resolution.

Ticket fields are addressed by display name or numeric id interchangeably
throughout the server; this module is what makes that work.
"""

import threading
from typing import Any, Callable, Hashable

from ..structures.error import NOTHING_MATCHES, SEVERAL_MATCH, UNKNOWN_VALUE, Error
from .. import config
from .http import get
from .sources import project_key, source_name


# Shared by the worker threads of batch mode and run_parallel, so every access
# holds _meta_lock. Cached values are treated as read-only by all callers.
_meta_cache: dict[Hashable, Any] = {}
_meta_lock = threading.Lock()
# One lock per cache key (a handful: kinds x sources), held while fetching.
_fetch_locks: dict[Hashable, threading.Lock] = {}


def cached_meta(key: Hashable, fetch_fn: Callable[[], Any]) -> Any:
    """Memoise a metadata fetch for the lifetime of the server process.

    Thread-safe, and fetches each key once: threads that miss the same key
    together wait for the first one's fetch instead of each sending a request
    (batch mode can start dozens at once, which would trip Backlog's rate
    limit). Fetches of different keys run concurrently.

    Input:
        key: Hashable cache key, e.g. ('users', 'main').
        fetch_fn: Zero-arg callable performing the actual fetch on a cache miss.
    Output:
        The cached value (fresh on first call, cached afterwards). Do not mutate it.
    """
    with _meta_lock:
        if key in _meta_cache:
            return _meta_cache[key]
        fetch_lock = _fetch_locks.setdefault(key, threading.Lock())
    with fetch_lock:
        with _meta_lock:
            if key in _meta_cache:
                return _meta_cache[key]
        value = fetch_fn()
        with _meta_lock:
            _meta_cache[key] = value
        return value


def clear_meta_cache() -> None:
    """Drop every cached metadata entry.

    Call after mutating project settings (categories, milestones, issue types)
    so later name→id lookups see the change.

    Input:  none.
    Output: None.
    """
    with _meta_lock:
        _meta_cache.clear()


def meta(source: str, kind: str) -> Any:
    """Fetch (and cache) one kind of project metadata.

    Input:
        source: Source name. Empty = default source.
        kind: A metadata kind of configs/backlog_api_config.json, e.g. 'statuses'.
    Output:
        The endpoint's JSON — a list of {id, name, ...} for every kind except
        'project', which returns a single dict.
    Raises:
        Error for an unknown kind.
    """
    endpoints = config.BACKLOG_API_CONFIG.get_metadata_endpoints()
    if kind not in endpoints:
        raise Error(UNKNOWN_VALUE, f"kind {kind!r}", f"valid: {list(endpoints)}")
    # Key on the resolved name so '' and the default source's name share an entry.
    return cached_meta((kind, source_name(source)),
                       lambda: get(source, endpoints[kind].format(project_key=project_key(source))))


def project_id(source: str) -> int:
    """Return the numeric project id of a source's project.

    Input:  source: Source name. Empty = default source.
    Output: project id as int.
    """
    return meta(source, "project")["id"]


def resolve_field_id(source: str, field: str, value: str) -> int:
    """Resolve one ticket-field value (name or numeric id) to its Backlog id.

    Matching is exact-name-first, then case-insensitive substring, so both
    'Closed' and 'clos' resolve. A purely numeric value is trusted as an id.
    The result is written to a ticket, so a name matching more than one
    option is an error rather than a guess at the first.

    Input:
        source: Source name. Empty = default source.
        field: A field of configs/issue_fields.json with a metadata kind, e.g. 'status'.
        value: Display name or numeric id as a string.
    Output:
        The matching id as int.
    Raises:
        Error listing the available names when nothing matches, or the
        candidates (with ids) when several do.
    """
    val = str(value).strip()
    if val.isdigit():
        return int(val)
    issue_field = config.ISSUE_FIELDS.get(field)
    if issue_field is None or issue_field.get_metadata_kind() is None:
        named_fields = [name for name in config.ISSUE_FIELDS if config.ISSUE_FIELDS[name].get_metadata_kind()]
        raise Error(UNKNOWN_VALUE, f"field {field!r}", f"valid: {named_fields}")
    options = meta(source, issue_field.get_metadata_kind())
    low = val.lower()
    exact = [o for o in options if (o.get("name") or "").lower() == low]
    hits = exact or [o for o in options if low in (o.get("name") or "").lower()]
    if not hits:
        raise Error(NOTHING_MATCHES, f"{field} {val!r}", f"available: {[o.get('name') for o in options]}")
    if len(hits) > 1:
        candidates = [f"{o.get('name')} (id {o['id']})" for o in hits]
        raise Error(SEVERAL_MATCH, f"{field} {val!r}", f"candidates: {candidates}")
    return int(hits[0]["id"])


def resolve_field_ids(source: str, field: str, value: str) -> list[int]:
    """Resolve a comma-separated list of names/ids for a multi-value field.

    Used by カテゴリー (category), マイルストーン (milestone) and
    発生バージョン (version), which Backlog accepts as repeated params.

    Input:
        source: Source name. Empty = default source.
        field: A field of configs/issue_fields.json with a metadata kind.
        value: Comma-separated names or ids, e.g. 'Sprint 1, Sprint 2'.
    Output:
        List of ids, in input order. Empty list when value is blank.
    """
    parts = [p.strip() for p in str(value).split(",") if p.strip()]
    return [resolve_field_id(source, field, p) for p in parts]


def resolve_users(source: str, name: str) -> list | None:
    """Resolve a partial user name to project member ids, for search filters.

    Input:
        source: Source name. Empty = default source.
        name: Partial display name, case-insensitive. Empty = no filter.
    Output:
        None when name is empty (meaning "do not filter"),
        list of matching id strings otherwise,
        ['-1'] when nothing matches so the search returns no rows instead of all.
    """
    if not name:
        return None
    users = meta(source, "users")
    matched = [u for u in users if name.lower() in u["name"].lower()]
    return [str(u["id"]) for u in matched] if matched else ["-1"]


def resolve_names(source: str, kind: str, name: str) -> list | None:
    """Resolve a partial name to metadata ids, for search filters.

    Input:
        source: Source name. Empty = default source.
        kind: Metadata kind, e.g. 'issue_types', 'priorities', 'categories'.
        name: Partial name, case-insensitive. Empty = no filter.
    Output:
        None when name is empty, list of matching id strings otherwise,
        ['-1'] when nothing matches (search then returns no rows).
    """
    if not name:
        return None
    items = meta(source, kind)
    matched = [i for i in items if name.lower() in (i.get("name") or "").lower()]
    return [str(i["id"]) for i in matched] if matched else ["-1"]
