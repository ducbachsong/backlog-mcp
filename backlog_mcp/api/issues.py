"""Paginated issue and comment fetching.

Backlog caps every list endpoint at 100 rows, so these helpers page until the
filter is exhausted or a caller-supplied cap is reached.
"""

from dataclasses import dataclass
from typing import Optional

from .http import get
from .slim import slim_comment


STATUS_MAP = {"open": 1, "in_progress": 2, "resolved": 3, "closed": 4}


@dataclass(frozen=True)
class IssueFilters:
    """Issue search filters shared by the listing and the count endpoint.

    Every field is optional: '' or None means "no filter".

    Fields:
        keyword: Free-text search over title and description.
        updated_since .. due_date_until: YYYY-MM-DD range bounds (inclusive,
            as Backlog applies them).
        assignee_ids .. parent_issue_ids: Id lists; an issue matches any id.
    """
    keyword: str = ""
    updated_since: str = ""
    updated_until: str = ""
    created_since: str = ""
    created_until: str = ""
    due_date_since: str = ""
    due_date_until: str = ""
    assignee_ids: Optional[list] = None
    created_by_ids: Optional[list] = None
    status_ids: Optional[list] = None
    issue_type_ids: Optional[list] = None
    priority_ids: Optional[list] = None
    category_ids: Optional[list] = None
    milestone_ids: Optional[list] = None
    parent_issue_ids: Optional[list] = None

    def query_params(self) -> dict:
        """Single-value query params for the filters that are set."""
        pairs = {
            "keyword": self.keyword,
            "updatedSince": self.updated_since, "updatedUntil": self.updated_until,
            "createdSince": self.created_since, "createdUntil": self.created_until,
            "dueDateSince": self.due_date_since, "dueDateUntil": self.due_date_until,
        }
        return {param: value for param, value in pairs.items() if value}

    def list_params(self, project_id: int) -> dict:
        """Repeated query params: the project plus every id-list filter that is set."""
        pairs = {
            "assigneeId[]": self.assignee_ids, "createdUserId[]": self.created_by_ids,
            "statusId[]": self.status_ids, "issueTypeId[]": self.issue_type_ids,
            "priorityId[]": self.priority_ids, "categoryId[]": self.category_ids,
            "milestoneId[]": self.milestone_ids, "parentIssueId[]": self.parent_issue_ids,
        }
        out = {"projectId[]": [project_id]}
        out.update({param: ids for param, ids in pairs.items() if ids})
        return out


def fetch_issues_raw(
    source: str, project_id: int, filters: IssueFilters = IssueFilters(),
    sort: str = "updated", order: str = "desc", max_count: Optional[int] = None,
) -> list:
    """Fetch issues page by page until the filters are exhausted or max_count is hit.

    Input:
        source: Source name. Empty = default source.
        project_id: Numeric project id to search inside.
        filters: Search filters; the default matches every issue.
        sort: Sort field ('updated', 'created', 'priority', 'status', 'dueDate').
        order: 'desc' or 'asc'.
        max_count: Stop after this many issues. None = fetch everything.
    Output:
        List of raw issue dicts (not slimmed).
    """
    query, lists = filters.query_params(), filters.list_params(project_id)
    all_issues, offset, count = [], 0, 100
    while True:
        if max_count is not None:
            remaining = max_count - len(all_issues)
            if remaining <= 0:
                break
            count = min(100, remaining)
        page_params = dict(query, count=count, offset=offset, sort=sort, order=order)
        page = get(source, "/issues", page_params, lists)
        all_issues.extend(page)
        if len(page) < count:
            break
        offset += count
    return all_issues


def count_issues(source: str, project_id: int, filters: IssueFilters = IssueFilters()) -> int:
    """Count the issues matching the filters without fetching them.

    Input:
        source: Source name. Empty = default source.
        project_id: Numeric project id to search inside.
        filters: Search filters; the default counts every issue.
    Output:
        Number of matching issues.
    """
    result = get(source, "/issues/count", filters.query_params(), filters.list_params(project_id))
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
    all_comments, min_id = [], None
    while True:
        base = {"count": 100, "order": "asc"}
        if min_id is not None:
            base["minId"] = min_id
        batch = get(source, f"/issues/{key}/comments", base)
        all_comments.extend(batch)
        if len(batch) < 100:
            break
        min_id = batch[-1]["id"] + 1
    return all_comments
