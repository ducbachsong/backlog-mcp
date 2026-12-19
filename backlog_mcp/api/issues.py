"""Paginated issue and comment fetching.

Backlog caps every list endpoint at page_size rows (configs/backlog_api_config.json),
so these helpers page until the filter is exhausted or a caller-supplied cap is reached.
"""

from typing import Optional

from .. import config
from ..structures.issue_filter import IssueFilter
from .http import get
from .slim import slim_comment


def fetch_issues_raw(
    source: str, project_id: int, filters: IssueFilter,
    sort: str = "updated", order: str = "desc", max_count: Optional[int] = None,
) -> list:
    """Fetch issues page by page until the filters are exhausted or max_count is hit.

    Input:
        source: Source name. Empty = default source.
        project_id: Numeric project id to search inside.
        filters: Search filters; IssueFilter() matches every issue.
        sort: Sort field ('updated', 'created', 'priority', 'status', 'dueDate').
        order: 'desc' or 'asc'.
        max_count: Stop after this many issues. None = fetch everything.
    Output:
        List of raw issue dicts (not slimmed).
    """
    query = filters.make_query_parameters()
    lists = filters.make_list_parameters(project_id)
    page_size = config.BACKLOG_API_CONFIG.get_page_size()
    all_issues, offset, count = [], 0, page_size
    while True:
        if max_count is not None:
            remaining = max_count - len(all_issues)
            if remaining <= 0:
                break
            count = min(page_size, remaining)
        page_params = dict(query, count=count, offset=offset, sort=sort, order=order)
        page = get(source, "/issues", page_params, lists)
        all_issues.extend(page)
        if len(page) < count:
            break
        offset += count
    return all_issues


def count_issues(source: str, project_id: int, filters: IssueFilter) -> int:
    """Count the issues matching the filters without fetching them.

    Input:
        source: Source name. Empty = default source.
        project_id: Numeric project id to search inside.
        filters: Search filters; IssueFilter() counts every issue.
    Output:
        Number of matching issues.
    """
    query = filters.make_query_parameters()
    lists = filters.make_list_parameters(project_id)
    result = get(source, "/issues/count", query, lists)
    return result.get("count", 0)


def fetch_recent_comments(source: str, key: str, n: int) -> list:
    """Fetch the N newest comments of one issue.

    Input:
        source: Source name. Empty = default source.
        key: Issue key, e.g. 'PROJECT-123'.
        n: How many comments to return, newest first.
    Output:
        List of slimmed comment dicts (see slim_comment).
    """
    batch = get(source, f"/issues/{key}/comments", {"count": n, "order": "desc"})
    return [slim_comment(c) for c in batch]


def fetch_all_comments(source: str, key: str) -> list:
    """Fetch every comment of one issue, oldest first, paging through the API.

    Input:
        source: Source name. Empty = default source.
        key: Issue key, e.g. 'PROJECT-123'.
    Output:
        List of raw comment dicts in chronological order.
    """
    page_size = config.BACKLOG_API_CONFIG.get_page_size()
    all_comments, min_id = [], None
    while True:
        base = {"count": page_size, "order": "asc"}
        if min_id is not None:
            base["minId"] = min_id
        batch = get(source, f"/issues/{key}/comments", base)
        all_comments.extend(batch)
        if len(batch) < page_size:
            break
        min_id = batch[-1]["id"] + 1
    return all_comments
