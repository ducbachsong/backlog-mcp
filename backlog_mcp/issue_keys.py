"""issue_keys.py: checks the issue keys the tools take before they go into a request's URL.

Issue keys are put into endpoint paths, so anything else ('/', '..', '?') could send a request to another endpoint, for
example a DELETE meant for an issue to /projects/KEY. Ticket text can steer the model, so the keys are checked here
rather than trusted.
"""

import re

from . import config
from .structures.error import NOT_AN_ISSUE_KEY, REQUIRED, TOO_MANY_ISSUE_KEYS, Error

# A project key (an upper-case letter, then letters, digits or '_'), '-' and a number; or an issue's numeric id, which
# Backlog takes in the same place.
ISSUE_KEY_PATTERN = re.compile(r"[A-Z][A-Z0-9_]*-\d+|\d+")
# The argument an error names when no issue key is given.
ISSUE_KEYS_ARGUMENT = "issue_keys"


def check_issue_key(value) -> str:
    """Returns an issue key or id without spaces and in upper case; anything else raises an error."""
    value_text = str(value)
    stripped_value = value_text.strip()
    issue_key = stripped_value.upper()
    if not ISSUE_KEY_PATTERN.fullmatch(issue_key):
        raise Error(NOT_AN_ISSUE_KEY, f"{value!r}")
    return issue_key


def normalize_keys(issue_keys) -> list[str]:
    """Returns the checked, distinct keys of one issue key or a list of them, in order; too many raise an error."""
    if issue_keys is None:
        return []
    if isinstance(issue_keys, str):
        issue_keys = [issue_keys]
    # A key given twice is kept once, so a write never sends the same change, and its comment, twice to one issue.
    checked_issue_keys = []
    for value in issue_keys:
        value_text = str(value)
        if not value_text.strip():
            continue
        issue_key = check_issue_key(value)
        if issue_key not in checked_issue_keys:
            checked_issue_keys.append(issue_key)
    # A longer list is refused rather than cut short, so no key is left out without a word.
    max_issue_keys = config.SERVER_CONFIG.get_max_issue_keys()
    key_count = len(checked_issue_keys)
    if key_count > max_issue_keys:
        raise Error(TOO_MANY_ISSUE_KEYS, f"at most {max_issue_keys}", f"got {key_count}")
    return checked_issue_keys


def require_keys(issue_keys) -> list[str]:
    """Returns the checked, distinct keys of one issue key or a list of them; none at all raises an error."""
    checked_issue_keys = normalize_keys(issue_keys)
    if not checked_issue_keys:
        raise Error(REQUIRED, ISSUE_KEYS_ARGUMENT)
    return checked_issue_keys
