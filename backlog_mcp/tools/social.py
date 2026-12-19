"""Tools: watchers and stars — who is following an issue, and what is liked."""

from typing import Any, Literal

from ..app import mcp
from ..batch import batch
from .. import api
from ..api import USE_DEFAULT_SOURCE
from ..common import check_issue_key
from ..structures.error import PASS_ONE_OF, REQUIRED, UNKNOWN_VALUE, Error


@mcp.tool()
@batch(parallel=False)
def manage_watchers(
    issue_key: str,
    source: str = USE_DEFAULT_SOURCE,
    action: Literal["list", "add", "delete"] = "list",
    user_id: int = 0,
) -> Any:
    """List, add or remove the users watching an issue.

    Args:
        issue_key: Issue key, e.g. 'PROJECT-123'.
        source: Source name from get_sources. Empty = default source.
        action: 'list' (default), 'add' or 'delete'.
        user_id: User id from get_project_metadata (kinds='users'). Required for
                 'add' and 'delete'.

    Returns:
        list of watcher dicts for action='list'; the affected watcher record for
        'add'/'delete'; {'error': message} for an unknown action or missing user_id.
    """
    issue_key = check_issue_key(issue_key)
    if action == "list":
        return api.get(source, f"/issues/{issue_key}/watchers")
    if not user_id:
        raise Error(REQUIRED, "user_id", f"for action={action!r}")
    if action == "add":
        return api.post(source, f"/issues/{issue_key}/watchers", {"userId": user_id})
    if action == "delete":
        return api.delete(source, f"/issues/{issue_key}/watchers/{user_id}")
    raise Error(UNKNOWN_VALUE, f"action {action!r}", "valid: list, add, delete")


@mcp.tool()
@batch(parallel=False)
def add_star(
    source: str = USE_DEFAULT_SOURCE,
    issue_id: int = 0,
    comment_id: int = 0,
    wiki_page_id: int = 0,
) -> dict:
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
    data: dict = {}
    if issue_id:
        data["issueId"] = issue_id
    elif comment_id:
        data["commentId"] = comment_id
    elif wiki_page_id:
        data["wikiPageId"] = wiki_page_id
    else:
        raise Error(PASS_ONE_OF, "issue_id, comment_id, wiki_page_id")
    return api.post(source, "/stars", data)
