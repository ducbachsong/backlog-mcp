"""Sentinels and small conversions shared by every tool module."""

import re


D = ""  # sentinel for "use default source"


KEEP = -1.0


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
        ValueError when the value is not an issue key or id.
    """
    key = str(value).strip().upper()
    if not _ISSUE_KEY_RE.fullmatch(key):
        raise ValueError(f"'{value}' is not an issue key like 'PROJECT-123'")
    return key


def normalize_keys(issue_keys, limit: int = 50) -> list[str]:
    """Normalise a single key or list of keys into a capped list of valid keys.

    Input:
        issue_keys: str, list of str, or None.
        limit: Maximum number of keys to keep (protects against huge batches).
    Output:
        List of non-empty issue keys, at most `limit` long.
    Raises:
        ValueError naming the first value that is not an issue key.
    """
    if issue_keys is None:
        return []
    if isinstance(issue_keys, str):
        issue_keys = [issue_keys]
    return [check_issue_key(k) for k in issue_keys if str(k).strip()][:limit]
