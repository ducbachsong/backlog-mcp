"""issue_pages.py: reads issues and comments a page at a time.

Backlog returns at most page_size rows from a list endpoint (configs/backlog_api_config.json), so these functions read
page after page until the filter runs out or the caller's limit is reached.
"""

from .. import config
from ..json_names import ASCENDING_TEXT, COUNT_KEY, DESCENDING_TEXT, ID_KEY, MIN_ID_KEY, OFFSET_KEY, ORDER_KEY, SORT_KEY
from ..structures.issue_filter import IssueFilter
from .endpoints import ISSUE_COMMENTS_ENDPOINT, ISSUES_COUNT_ENDPOINT, ISSUES_ENDPOINT
from .http import get
from .json_trimming import slim_comment, slim_each


def fetch_issues(source_name: str, project_id: int, issue_filter: IssueFilter, sort: str, order: str, max_count: int) -> list:
    """Returns up to max_count issues of a project that match the filter, as Backlog's JSON."""
    query = issue_filter.make_query_parameters()
    list_parameters = issue_filter.make_list_parameters(project_id)
    page_size = config.BACKLOG_API_CONFIG.get_page_size()
    issues = []
    offset = 0
    remaining = max_count
    while remaining > 0:
        count = min(page_size, remaining)
        page_parameters = dict(query)
        page_parameters[COUNT_KEY] = count
        page_parameters[OFFSET_KEY] = offset
        page_parameters[SORT_KEY] = sort
        page_parameters[ORDER_KEY] = order
        page = get(source_name, ISSUES_ENDPOINT, page_parameters, list_parameters)
        issues.extend(page)
        # A short page is the last one.
        page_length = len(page)
        if page_length < count:
            break
        offset = offset + count
        remaining = remaining - count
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
    return slim_each(comments, slim_comment)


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
