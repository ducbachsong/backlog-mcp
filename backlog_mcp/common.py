"""Sentinels and small conversions shared by every tool module."""

import re

from . import config

from .structures.error import NOT_AN_ISSUE_KEY, TOO_MANY_ISSUE_KEYS, Error


# Default for every tool's `source` argument. An empty source name means
# config.DEFAULT_SOURCE (see api.sources.source_name); this constant names that
# convention in signatures.
USE_DEFAULT_SOURCE = ""


# The most distinct issue keys one call may act on.
MAX_ISSUE_KEYS = config.SERVER_CONFIG.get_max_issue_keys()


# A project key (upper-case letter, then letters / digits / '_'), '-', number;
# or a bare numeric issue id, which Backlog accepts in the same URL slot.
_ISSUE_KEY_RE = re.compile(r"[A-Z][A-Z0-9_]*-\d+|\d+")


def check_issue_key(value) -> str:
    """Validate an issue key (or numeric issue id) before it goes into a URL path.

    Keys are interpolated into request paths, so anything else — '/', '..',
    '?' — could point the request at a different endpoint (e.g. a DELETE meant
    for an issue reaching /projects/KEY). Ticket text can steer the model, so
    the shape is checked here rather than trusted.

    Input:
        value: Issue key such as 'PROJECT-123' (case-insensitive) or a numeric id.
    Output:
        The key, stripped and upper-cased.
    Raises:
        Error when the value is not an issue key or id.
    """
    key = str(value).strip().upper()
    if not _ISSUE_KEY_RE.fullmatch(key):
        raise Error(NOT_AN_ISSUE_KEY, repr(value))
    return key


def normalize_keys(issue_keys, limit: int = MAX_ISSUE_KEYS) -> list[str]:
    """Normalise a single key or list of keys into a list of distinct valid keys.

    Duplicates are dropped (first occurrence kept) so a write tool never
    sends the same change — and its comment — twice to one issue.

    Input:
        issue_keys: str, list of str, or None.
        limit: Maximum number of distinct keys (protects against huge batches).
    Output:
        Non-empty, distinct issue keys in input order.
    Raises:
        Error naming the first value that is not an issue key, or when
        there are more than `limit` distinct keys — rather than silently
        acting on only the first `limit`.
    """
    if issue_keys is None:
        return []
    if isinstance(issue_keys, str):
        issue_keys = [issue_keys]
    keys = list(dict.fromkeys(check_issue_key(k) for k in issue_keys if str(k).strip()))
    if len(keys) > limit:
        raise Error(TOO_MANY_ISSUE_KEYS, f"at most {limit}", f"got {len(keys)}")
    return keys
