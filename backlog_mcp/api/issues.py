"""issues.py: reads issues and comments a page at a time.

Backlog returns at most page_size rows from a list endpoint (configs/backlog_api_config.json), so these functions read
page after page until the filter runs out or the caller's limit is reached.
"""

from typing import Optional

from .. import config
from ..json_names import ASCENDING_TEXT, COUNT_KEY, DESCENDING_TEXT, ID_KEY, MIN_ID_KEY, OFFSET_KEY, ORDER_KEY, SORT_KEY
from ..structures.issue_filter import IssueFilter
from .endpoints import ISSUE_COMMENTS_ENDPOINT, ISSUES_COUNT_ENDPOINT, ISSUES_ENDPOINT
from .http import get
from .slim import slim_comment

# The field issues are sorted by when the caller names none.
DEFAULT_SORT_FIELD = "updated"


def fetch_issues(source_name: str, project_id: int, issue_filter: IssueFilter, sort: str = DEFAULT_SORT_FIELD, order: str = DESCENDING_TEXT, max_count: Optional[int] = None) -> list:
    """Returns the issues of a project that match the filter, as Backlog's JSON, up to max_count when one is given."""
    query = issue_filter.make_query_parameters()
    list_parameters = issue_filter.make_list_parameters(project_id)
    page_size = config.BACKLOG_API_CONFIG.get_page_size()
    issues = []
    offset = 0
    while True:
        count = page_size
        if max_count is not None:
            remaining = max_count - len(issues)
            if remaining <= 0:
                break
            count = min(page_size, remaining)
        page_parameters = dict(query)
        page_parameters[COUNT_KEY] = count
        page_parameters[OFFSET_KEY] = offset
        page_parameters[SORT_KEY] = sort
        page_parameters[ORDER_KEY] = order
        page = get(source_name, ISSUES_ENDPOINT, page_parameters, list_parameters)
        issues.extend(page)
        # A short page is the last one.
        if len(page) < count:
            break
        offset = offset + count
    return issues


def count_issues(source_name: str, project_id: int, issue_filter: IssueFilter) -> int:
    """Returns how many issues of a project match the filter, without reading them."""
    query = issue_filter.make_query_parameters()
    list_parameters = issue_filter.make_list_parameters(project_id)
    count_json = get(source_name, ISSUES_COUNT_ENDPOINT, query, list_parameters)
    return count_json.get(COUNT_KEY, 0)


def fetch_recent_comments(source_name: str, issue_key: str, count: int) -> list:
    """Returns an issue's newest comments, newest first, slimmed."""
    endpoint = ISSUE_COMMENTS_ENDPOINT.format(issue_key=issue_key)
    parameters = {COUNT_KEY: count, ORDER_KEY: DESCENDING_TEXT}
    comments = get(source_name, endpoint, parameters)
    slim_comments = []
    for comment_json in comments:
        slim_comment_json = slim_comment(comment_json)
        slim_comments.append(slim_comment_json)
    return slim_comments


def fetch_all_comments(source_name: str, issue_key: str) -> list:
    """Returns every comment of an issue, oldest first, as Backlog's JSON."""
    endpoint = ISSUE_COMMENTS_ENDPOINT.format(issue_key=issue_key)
    page_size = config.BACKLOG_API_CONFIG.get_page_size()
    comments = []
    min_id = None
    while True:
        parameters = {COUNT_KEY: page_size, ORDER_KEY: ASCENDING_TEXT}
        if min_id is not None:
            parameters[MIN_ID_KEY] = min_id
        page = get(source_name, endpoint, parameters)
        comments.extend(page)
        if len(page) < page_size:
            break
        # The comments come oldest first, so the next page starts after the last id read.
        last_comment_json = page[-1]
        min_id = last_comment_json[ID_KEY] + 1
    return comments
