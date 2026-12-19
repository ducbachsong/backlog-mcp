"""social.py: the tools for who follows an issue, and what is starred."""

from typing import Any, Literal

from .. import api
from ..api import USE_DEFAULT_SOURCE
from ..api.endpoints import ISSUE_WATCHER_ENDPOINT, ISSUE_WATCHERS_ENDPOINT, STARS_ENDPOINT
from ..app import mcp
from ..batch import batch_in_order
from ..issue_keys import check_issue_key
from ..json_names import ADD_TEXT, COMMENT_ID_KEY, DELETE_TEXT, ISSUE_ID_KEY, LIST_TEXT, USER_ID_KEY, WIKI_PAGE_ID_KEY
from ..structures.error import PASS_ONE_OF, REQUIRED, Error

# The argument a watcher change needs, as an error names it.
USER_ID_ARGUMENT = "user_id"
# The arguments a star takes one of, as an error names them.
STAR_TARGET_ARGUMENTS = "issue_id, comment_id, wiki_page_id"


@mcp.tool()
@batch_in_order
def manage_watchers(issue_key: str, source: str = USE_DEFAULT_SOURCE, action: Literal[LIST_TEXT, ADD_TEXT, DELETE_TEXT] = LIST_TEXT, user_id: int = 0) -> Any:
    """List, add or remove the users watching an issue.

    Args:
        issue_key: Issue key, e.g. 'PROJECT-123'.
        source: Source name from get_sources. Empty = default source.
        action: 'list' (default), 'add' or 'delete'.
        user_id: User id from get_project_metadata (kinds='users'). Required for
                 'add' and 'delete'.

    Returns:
        list of watcher dicts for action='list'; the affected watcher record for
        'add'/'delete'; {'error': message} when user_id is missing.
    """
    checked_issue_key = check_issue_key(issue_key)
    watchers_endpoint = ISSUE_WATCHERS_ENDPOINT.format(issue_key=checked_issue_key)
    if action == LIST_TEXT:
        return api.get(source, watchers_endpoint)
    if not user_id:
        raise Error(REQUIRED, USER_ID_ARGUMENT, f"for action={action!r}")
    if action == ADD_TEXT:
        return api.post(source, watchers_endpoint, {USER_ID_KEY: user_id})
    watcher_endpoint = ISSUE_WATCHER_ENDPOINT.format(issue_key=checked_issue_key, user_id=user_id)
    return api.delete(source, watcher_endpoint)


@mcp.tool()
@batch_in_order
def add_star(source: str = USE_DEFAULT_SOURCE, issue_id: int = 0, comment_id: int = 0, wiki_page_id: int = 0) -> dict:
    """Add a star (like) to an issue, comment, or wiki page.
    Provide exactly one of: issue_id, comment_id, or wiki_page_id.

    Args:
        source: Source name from get_sources. Empty = default source.
        issue_id: Numeric issue id — NOT the key like 'PROJECT-123'. Get it from
                  get_issue (the 'id' field of the full record).
        comment_id: Comment id from get_comments.
        wiki_page_id: Wiki page id from get_wikis.

    Returns:
        dict: Backlog's response (empty on success), or {'error': message} when
        no target was given.
    """
    if issue_id:
        star_form = {ISSUE_ID_KEY: issue_id}
    elif comment_id:
        star_form = {COMMENT_ID_KEY: comment_id}
    elif wiki_page_id:
        star_form = {WIKI_PAGE_ID_KEY: wiki_page_id}
    else:
        raise Error(PASS_ONE_OF, STAR_TARGET_ARGUMENTS)
    return api.post(source, STARS_ENDPOINT, star_form)
