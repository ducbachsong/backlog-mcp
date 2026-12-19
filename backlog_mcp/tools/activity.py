"""activity.py: the tools that tell what happened lately, from the space's feed down to what the API user read."""

from typing import Any, Literal

from .. import api, config
from ..api import USE_DEFAULT_SOURCE
from ..api.endpoints import (
    NOTIFICATION_READ_ENDPOINT, NOTIFICATIONS_COUNT_ENDPOINT, NOTIFICATIONS_ENDPOINT, NOTIFICATIONS_READ_ENDPOINT,
    PROJECT_ACTIVITIES_ENDPOINT, RECENTLY_VIEWED_ISSUES_ENDPOINT, RECENTLY_VIEWED_WIKIS_ENDPOINT,
    SPACE_ACTIVITIES_ENDPOINT,
)
from ..app import mcp
from ..batch import batch_in_order, batch_in_parallel
from ..json_names import (
    ACTIVITY_TYPE_IDS_KEY, ALREADY_READ_KEY, ASCENDING_TEXT, COUNT_KEY, DESCENDING_TEXT, ISSUE_KEY, ISSUES_TEXT,
    MAX_ID_KEY, MIN_ID_KEY, ORDER_KEY, PAGE_KEY, PROJECT_TEXT, RESOURCE_ALREADY_READ_KEY, SPACE_TEXT, WIKIS_TEXT,
)

# What separates the activity type ids.
TYPE_ID_SEPARATOR = ","


@mcp.tool()
@batch_in_parallel
def get_activities(source: str = USE_DEFAULT_SOURCE, scope: Literal[PROJECT_TEXT, SPACE_TEXT] = PROJECT_TEXT, activity_type: str = "", count: int = 20, order: Literal[DESCENDING_TEXT, ASCENDING_TEXT] = DESCENDING_TEXT, min_id: int = 0, max_id: int = 0) -> list:
    """Get the recent activity feed — who changed what, and when.

    Args:
        source: Source name from get_sources. Empty = default source.
        scope: 'project' (default) = this source's project only,
               'space' = every project in the Backlog space.
        activity_type: Comma-separated type ids to filter.
            1=IssueCreated 2=IssueUpdated 3=IssueCommented 4=IssueDeleted
            5=WikiCreated 6=WikiUpdated 7=WikiDeleted 12=GitPushed
            14=IssueBulkUpdated 18=PullRequestAdded 19=PullRequestUpdated
            Empty = all types.
        count: Number of activities (default 20, max 100).
        order: 'desc' (newest first, default) or 'asc'.
        min_id: Only activities with id >= this value. scope='space' only.
        max_id: Only activities with id <= this value. scope='space' only.

    Returns:
        list: slim activity dicts — {'id', 'type', 'project', 'summary',
        'createdUser', 'created'}, summary truncated to 100 characters.
    """
    limited_count = config.BACKLOG_API_CONFIG.limit_count(count)
    parameters = {COUNT_KEY: limited_count, ORDER_KEY: order}
    if min_id:
        parameters[MIN_ID_KEY] = min_id
    if max_id:
        parameters[MAX_ID_KEY] = max_id
    list_parameters = _make_activity_type_parameters(activity_type)
    endpoint = _make_activities_endpoint(source, scope)
    activities = api.get(source, endpoint, parameters, list_parameters)
    return api.slim_each(activities, api.slim_activity)


@mcp.tool()
@batch_in_parallel
def get_recently_viewed(source: str = USE_DEFAULT_SOURCE, kind: Literal[ISSUES_TEXT, WIKIS_TEXT] = ISSUES_TEXT, count: int = 20) -> list:
    """Get what the authenticated user looked at most recently — handy for
    "the ticket I was just on" without knowing its key.

    Args:
        source: Source name from get_sources. Empty = default source.
        kind: 'issues' (default) or 'wikis'.
        count: Number of items (default 20, max 100).

    Returns:
        list: slim issue dicts (kind='issues') or slim wiki dicts (kind='wikis'),
        newest first.
    """
    limited_count = config.BACKLOG_API_CONFIG.limit_count(count)
    if kind == WIKIS_TEXT:
        return _read_recently_viewed(source, RECENTLY_VIEWED_WIKIS_ENDPOINT, PAGE_KEY, api.slim_wiki, limited_count)
    return _read_recently_viewed(source, RECENTLY_VIEWED_ISSUES_ENDPOINT, ISSUE_KEY, api.slim_issue, limited_count)


@mcp.tool()
@batch_in_parallel
def get_notifications(source: str = USE_DEFAULT_SOURCE, already_read: bool = False, count: int = 20, order: Literal[DESCENDING_TEXT, ASCENDING_TEXT] = DESCENDING_TEXT, count_only: bool = False) -> Any:
    """Get the authenticated user's Backlog notifications, or just their count.

    Args:
        source: Source name from get_sources. Empty = default source.
        already_read: False (default) = unread only. True = already-read only.
        count: Number of notifications (default 20, max 100). Ignored when count_only=True.
        order: 'desc' (newest first, default) or 'asc'.
        count_only: True = return only how many notifications match.

    Returns:
        {'count': int} when count_only=True; otherwise a list of slim
        notification dicts — {'id', 'alreadyRead', 'reason', 'issueKey',
        'issueSummary', 'sender', 'created'}.
    """
    already_read_text = api.make_flag_text(already_read)
    if count_only:
        return _count_notifications(source, already_read_text)
    return _list_notifications(source, already_read_text, count, order)


@mcp.tool()
@batch_in_order
def mark_notifications_read(source: str = USE_DEFAULT_SOURCE, notification_id: int = 0) -> dict:
    """Mark one notification — or every notification — as read.

    Args:
        source: Source name from get_sources. Empty = default source.
        notification_id: Id from get_notifications. 0 (default) marks ALL
                         notifications read and resets the unread counter to 0.

    Returns:
        dict: Backlog's response for the marked notification, or the reset result
        when notification_id=0.
    """
    if notification_id:
        endpoint = NOTIFICATION_READ_ENDPOINT.format(notification_id=notification_id)
        return api.post(source, endpoint, {})
    return api.post(source, NOTIFICATIONS_READ_ENDPOINT, {})


def _make_activity_type_parameters(activity_type: str) -> dict | None:
    """Returns the repeated parameter of the activity type ids a comma-separated list names, or None for every type."""
    type_ids = []
    parts = activity_type.split(TYPE_ID_SEPARATOR)
    for part in parts:
        type_id_text = part.strip()
        if type_id_text.isdigit():
            type_id = int(type_id_text)
            type_ids.append(type_id)
    if not type_ids:
        return None
    return {ACTIVITY_TYPE_IDS_KEY: type_ids}


def _make_activities_endpoint(source: str, scope: str) -> str:
    """Returns the endpoint of the space's activity, or of the source's project's."""
    if scope == SPACE_TEXT:
        return SPACE_ACTIVITIES_ENDPOINT
    project_key = api.read_project_key(source)
    return PROJECT_ACTIVITIES_ENDPOINT.format(project_key=project_key)


def _read_recently_viewed(source: str, endpoint: str, item_key: str, slim: Any, count: int) -> list:
    """Returns the items the API user viewed last, newest first, each slimmed from the record under item_key."""
    parameters = {COUNT_KEY: count, ORDER_KEY: DESCENDING_TEXT}
    viewed_items = api.get(source, endpoint, parameters)
    slim_items = []
    for viewed_item_json in viewed_items:
        item_json = viewed_item_json.get(item_key, {})
        slim_item_json = slim(item_json)
        slim_items.append(slim_item_json)
    return slim_items


def _count_notifications(source: str, already_read_text: str) -> dict:
    """Returns {'count': n}: how many of the API user's notifications are read, or unread."""
    parameters = {ALREADY_READ_KEY: already_read_text, RESOURCE_ALREADY_READ_KEY: already_read_text}
    count_json = api.get(source, NOTIFICATIONS_COUNT_ENDPOINT, parameters)
    notification_count = count_json.get(COUNT_KEY, 0)
    return {COUNT_KEY: notification_count}


def _list_notifications(source: str, already_read_text: str, count: int, order: str) -> list:
    """Returns the API user's read, or unread, notifications, slimmed."""
    limited_count = config.BACKLOG_API_CONFIG.limit_count(count)
    parameters = {COUNT_KEY: limited_count, ORDER_KEY: order, ALREADY_READ_KEY: already_read_text}
    notifications = api.get(source, NOTIFICATIONS_ENDPOINT, parameters)
    return api.slim_each(notifications, api.slim_notification)
