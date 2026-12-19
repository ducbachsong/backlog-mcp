"""issues.py: the tools that read, create, update and delete issues.

update_issues is the one write path for every ticket field; issue_fields.build_issue_fields says why they all go in
one request.
"""

import functools
from typing import Literal, Optional

from .. import api, attachment_upload, config
from ..api import USE_DEFAULT_SOURCE
from ..api.endpoints import CHILD_ISSUES_ENDPOINT, ISSUE_ENDPOINT, ISSUES_ENDPOINT
from ..app import mcp
from ..batch import batch_in_order, batch_in_parallel
from ..issue_keys import check_issue_key, require_keys
from ..issue_fields import apply_mentions, build_issue_fields, list_notified_names, make_issue_filter, read_user_ids
from ..json_names import (
    ACTUAL_HOURS_FIELD_KEY, ALL_TEXT, ASCENDING_TEXT, ASSIGNEE_FIELD_KEY, ATTACHED_KEY, ATTACHMENT_IDS_KEY,
    BOTH_TEXT, CATEGORY_FIELD_KEY, CHILDREN_KEY, CHILDREN_TEXT, COMMENT_KEY, COUNT_KEY, DELETED_KEY, DESCENDING_TEXT,
    DESCRIPTION_FIELD_KEY, DUE_DATE_FIELD_KEY, ERROR_KEY, ESTIMATED_HOURS_FIELD_KEY, FAILED_KEY, FAILURES_KEY,
    FIELDS_KEY, ID_KEY, ISSUE_KEY_KEY, ISSUE_TYPE_FIELD_KEY, ISSUE_TYPES_KIND_KEY, ISSUES_KEY, MILESTONE_FIELD_KEY,
    NOTIFIED_KEY, NOTIFIED_USER_IDS_KEY, OFFSET_KEY, PARENT_ISSUE_ID_FIELD_KEY, PARENT_ISSUE_ID_KEY, PARENT_KEY,
    PARENT_TEXT, PRIORITY_FIELD_KEY, PROJECT_ID_KEY, RESOLUTION_FIELD_KEY, START_DATE_FIELD_KEY, STATUS_FIELD_KEY,
    SUMMARY_FIELD_KEY, TOTAL_KEY, UPDATED_KEY, VERSION_FIELD_KEY,
)
from ..structures.error import NO_ISSUE_TYPES, NOTHING_TO_UPDATE, Error
from ..structures.issue_filter import IssueFilter
from ..structures.stash_entry import StashEntry

# The field issues are sorted by when the caller names none.
DEFAULT_SORT_FIELD = "updated"
# The body a new issue gets when it is given none: Backlog requires the parameter.
EMPTY_DESCRIPTION = ""


@mcp.tool()
@batch_in_parallel
def get_issues(source: str = USE_DEFAULT_SOURCE, status: str = ALL_TEXT, assignee: str = "", created_by: str = "", keyword: str = "", issue_type: str = "", priority: str = "", category: str = "", milestone: str = "", updated_since: str = "", updated_until: str = "", created_since: str = "", created_until: str = "", due_date_since: str = "", due_date_until: str = "", sort: str = DEFAULT_SORT_FIELD, order: Literal[DESCENDING_TEXT, ASCENDING_TEXT] = DESCENDING_TEXT, limit: int = 20, count_only: bool = False) -> dict:
    """Search and list Backlog issues with filters. Main tool for listing/filtering tickets.
    Set count_only=True to get just the number of matches (dashboards, progress checks).

    Args:
        source: Source name from get_sources. Empty = default source.
        status: Filter by status. Values: 'open', 'in_progress', 'resolved', 'closed', 'all'.
                Combine multiple with comma, e.g. 'open,in_progress'.
        assignee: Assignee name (partial match, case-insensitive). Empty = all.
        created_by: Creator name (partial match). Empty = all.
        keyword: Keyword to search in title and description. Empty = all.
        issue_type: Issue type name (partial match: 'Bug', 'Task', 'Feature'). Empty = all.
        priority: Priority name (partial match: 'High', 'Normal', 'Low'). Empty = all.
        category: Category name (partial match). Empty = all.
        milestone: Milestone/sprint name (partial match). Empty = all.
        updated_since: Issues updated from this date (YYYY-MM-DD format).
        updated_until: Issues updated until this date (YYYY-MM-DD format).
        created_since: Issues created from this date (YYYY-MM-DD format).
        created_until: Issues created until this date (YYYY-MM-DD format).
        due_date_since: Issues with due date from this date (YYYY-MM-DD format).
        due_date_until: Issues with due date until this date (YYYY-MM-DD format).
        sort: Sort by field — 'updated' (default), 'created', 'priority', 'status', 'dueDate'.
        order: Sort order — 'desc' (default, newest first) or 'asc'.
        limit: Max issues to return (default 20, max 100). Ignored when count_only=True.
        count_only: True = return only the match count, skipping issue bodies.

    Returns:
        dict: {'count': int} when count_only=True, otherwise
              {'total': int, 'issues': [slim issue dicts]} where each issue holds
              issueKey, summary, status, issueType, priority, resolution, assignee,
              category, milestone, version, dates and hours.
    """
    project_id = api.read_project_id(source)
    issue_filter = make_issue_filter(source, status, assignee, created_by, issue_type, priority, category, milestone)
    issue_filter.set_keyword(keyword)
    issue_filter.set_updated_since(updated_since)
    issue_filter.set_updated_until(updated_until)
    issue_filter.set_created_since(created_since)
    issue_filter.set_created_until(created_until)
    issue_filter.set_due_date_since(due_date_since)
    issue_filter.set_due_date_until(due_date_until)
    if count_only:
        issue_count = api.count_issues(source, project_id, issue_filter)
        return {COUNT_KEY: issue_count}
    return _list_issues(source, project_id, issue_filter, sort, order, limit)


@mcp.tool()
@batch_in_parallel
def get_issue(issue_keys: list[str], source: str = USE_DEFAULT_SOURCE, full: bool = True) -> dict:
    """Get one or many issues by key. Multiple keys are fetched in parallel and
    returned in input order — always prefer one call with N keys over N calls.

    Args:
        issue_keys: Issue keys, e.g. ['PROJECT-123'] or ['KEY-1', 'KEY-2']. Max 50.
        source: Source name from get_sources. Empty = default source.
        full: True (default) = complete issue records including description and
              custom fields. False = slim records (same shape as get_issues).

    Returns:
        dict: {'total': int, 'issues': [...]} in the order the keys were given.
        A key that failed appears as {'issueKey': key, 'error': message} instead
        of an issue, so one bad key never fails the batch.
    """
    checked_issue_keys = require_keys(issue_keys)
    read_issue = functools.partial(_read_issue, source)
    results = api.run_in_parallel(checked_issue_keys, read_issue)
    issues = []
    for issue_key in checked_issue_keys:
        issue_json = results[issue_key]
        if ERROR_KEY in issue_json:
            issue_json = {ISSUE_KEY_KEY: issue_key, ERROR_KEY: issue_json[ERROR_KEY]}
        elif not full:
            issue_json = api.slim_issue(issue_json)
        issues.append(issue_json)
    issue_count = len(issues)
    return {TOTAL_KEY: issue_count, ISSUES_KEY: issues}


@mcp.tool()
@batch_in_parallel
def get_related_issues(issue_key: str, source: str = USE_DEFAULT_SOURCE, relation: Literal[CHILDREN_TEXT, PARENT_TEXT, BOTH_TEXT] = CHILDREN_TEXT) -> dict:
    """Walk the parent/child (sub-task) relationship of an issue.

    Args:
        issue_key: Issue key to start from, e.g. 'PROJECT-123'.
        source: Source name from get_sources. Empty = default source.
        relation: 'children' (default) = its sub-tasks, 'parent' = its parent
                  issue, 'both' = both directions in one call.

    Returns:
        dict: {'parent': issue dict or None, 'children': [issue dicts]} — only the
        requested directions are present. 'parent' is None when the issue is not
        a sub-task, and 'children' is [] when it has no sub-tasks.
    """
    checked_issue_key = check_issue_key(issue_key)
    related_json = {}
    if relation == PARENT_TEXT or relation == BOTH_TEXT:
        related_json[PARENT_KEY] = _read_parent(source, checked_issue_key)
    if relation == CHILDREN_TEXT or relation == BOTH_TEXT:
        related_json[CHILDREN_KEY] = _read_children(source, checked_issue_key)
    return related_json


@mcp.tool()
@batch_in_order
def create_issue(source: str, summary: str, description: str = "", issue_type: str = "", priority: str = "", assignee: str = "", milestone: str = "", category: str = "", version: str = "", start_date: str = "", due_date: str = "", estimated_hours: Optional[float] = None, actual_hours: Optional[float] = None, parent_issue_id: int = 0, mention_user_ids: Optional[list[int]] = None, attachments: Optional[list[str]] = None, embed_images: bool = True) -> dict:
    """Create a new issue, setting every field (and attaching files) in one request.
    ⚠️ CONFIRM WITH USER before calling — show the issue details and files first.
    Workflow: get_project_metadata → confirm → create_issue.

    Args:
        source: Target source from get_sources (required — must be explicit).
        summary: Issue title (required).
        description: Detailed description (Backlog Markdown).
        issue_type: 種別 — name or id from get_project_metadata (kinds='issue_types').
                    Required by Backlog; empty falls back to the project's first type.
        priority: 優先度 — name or id. Empty = Normal (中).
        assignee: 担当者 — member name or user id. Empty = unassigned.
        milestone: マイルストーン — name(s) or id(s), comma-separated for several.
        category: カテゴリー — name(s) or id(s), comma-separated.
        version: 発生バージョン — name(s) or id(s), comma-separated.
        start_date: 開始日 (YYYY-MM-DD).
        due_date: 期限日 (YYYY-MM-DD).
        estimated_hours: 予定時間 in hours. Omit to leave unset.
        actual_hours: 実績時間 in hours. Omit to leave unset.
        parent_issue_id: Numeric id of the parent issue to file this under as a sub-task.
        mention_user_ids: User ids to notify about the new issue (bell + email).
        attachments: Files to attach — stash handles ('f1', from get_attachments
                     save=True or manage_files) and/or local file paths inside the
                     upload allowlist.
        embed_images: True (default) = image files not already referenced in the
                      description are appended to it as inline images.

    Returns:
        dict: the created issue as returned by Backlog (id, issueKey, summary,
        attachments, ...), or {'error': message, ...} when a field name could not
        be resolved or a file ref is bad (nothing is created then).
    """
    # Every attachment is checked before anything is written.
    entries = attachment_upload.prepare(attachments)
    if entries and embed_images:
        description = attachment_upload.embed_images(source, description, entries)
    field_values = {
        SUMMARY_FIELD_KEY: summary,
        DESCRIPTION_FIELD_KEY: description,
        ISSUE_TYPE_FIELD_KEY: issue_type,
        PRIORITY_FIELD_KEY: priority,
        ASSIGNEE_FIELD_KEY: assignee,
        MILESTONE_FIELD_KEY: milestone,
        CATEGORY_FIELD_KEY: category,
        VERSION_FIELD_KEY: version,
        START_DATE_FIELD_KEY: start_date,
        DUE_DATE_FIELD_KEY: due_date,
        ESTIMATED_HOURS_FIELD_KEY: estimated_hours,
        ACTUAL_HOURS_FIELD_KEY: actual_hours,
        PARENT_ISSUE_ID_FIELD_KEY: parent_issue_id,
    }
    form = build_issue_fields(source, field_values)
    form[PROJECT_ID_KEY] = api.read_project_id(source)
    _add_required_fields(source, form)
    notified_user_ids = read_user_ids(mention_user_ids)
    if notified_user_ids:
        form[NOTIFIED_USER_IDS_KEY] = notified_user_ids
    if entries:
        form[ATTACHMENT_IDS_KEY] = attachment_upload.upload(source, entries)
    return api.post(source, ISSUES_ENDPOINT, form)


@mcp.tool()
@batch_in_order
def update_issues(issue_keys: list[str], source: str = USE_DEFAULT_SOURCE, summary: str = "", description: str = "", status: str = "", assignee: str = "", priority: str = "", issue_type: str = "", resolution: str = "", milestone: str = "", category: str = "", version: str = "", start_date: str = "", due_date: str = "", estimated_hours: Optional[float] = None, actual_hours: Optional[float] = None, parent_issue_id: int = 0, comment: str = "", mention_user_ids: Optional[list[int]] = None, clear_fields: str = "", attachments: Optional[list[str]] = None, embed_images: bool = True) -> dict:
    """Update any combination of ticket fields on one or many issues — the single
    write tool for 状態 / 担当者 / 優先度 / マイルストーン / カテゴリー / 発生バージョン /
    開始日 / 期限日 / 予定時間 / 実績時間 / 完了理由, plus an optional comment, mention
    and attached files.

    Everything you pass is sent in ONE request per issue, so the Backlog change
    history (課題の変更履歴) gets a single entry. Do not call this repeatedly to
    change one field at a time.
    ⚠️ CONFIRM WITH USER before calling — list which issues and fields change.
    Fields left at their default ('' / null / 0) are NOT modified.

    Args:
        issue_keys: Issue key or list of keys, e.g. ['PROJECT-123']. Max 50 —
                    several keys are updated in parallel with the same values.
        source: Source name from get_sources. Empty = default source.
        summary: New title.
        description: New description (replaces the whole body).
        status: 状態 — name or id, e.g. 'Closed' / '4'.
        assignee: 担当者 — member name or user id.
        priority: 優先度 — name or id, e.g. 'High'.
        issue_type: 種別 — name or id.
        resolution: 完了理由 — name or id, e.g. 'Fixed'. Usually set together with
                    status='Closed'.
        milestone: マイルストーン — name(s) or id(s), comma-separated to set several.
        category: カテゴリー — name(s) or id(s), comma-separated.
        version: 発生バージョン — name(s) or id(s), comma-separated.
        start_date: 開始日 (YYYY-MM-DD).
        due_date: 期限日 (YYYY-MM-DD).
        estimated_hours: 予定時間 in hours (0 is a valid value; omit to keep current).
        actual_hours: 実績時間 in hours (0 is a valid value; omit to keep current).
        parent_issue_id: Numeric id of a new parent issue.
        comment: Comment posted as part of this same update.
        mention_user_ids: User ids to mention and notify (bell + email), from
                          get_project_metadata (kinds='users'). The mention is
                          rendered as a real Backlog mention inside `comment`:
                          write '@Display Name' where it belongs, or omit it and
                          the mention is prepended.
        clear_fields: Comma-separated fields to blank out instead of setting:
                      assignee, resolution, start_date, due_date, estimated_hours,
                      actual_hours, category, milestone, version.
        attachments: Files to attach to every listed issue — stash handles ('f1')
                     and/or local file paths inside the upload allowlist.
        embed_images: True (default) = image files not already referenced in
                      `comment` are appended to it as inline images (a comment is
                      then posted even if none was given).

    Returns:
        dict: {'updated': int, 'failed': int, 'fields': [changed Backlog params],
               'notified': [user names] (only when mention_user_ids was used),
               'attached': [file names] (only when attachments were given),
               'issues': [slim issue dicts for the successes],
               'failures': {issue key: error message}}.
    """
    checked_issue_keys = require_keys(issue_keys)
    # Every attachment is checked before anything is written.
    entries = attachment_upload.prepare(attachments)
    field_values = {
        SUMMARY_FIELD_KEY: summary,
        DESCRIPTION_FIELD_KEY: description,
        STATUS_FIELD_KEY: status,
        ASSIGNEE_FIELD_KEY: assignee,
        PRIORITY_FIELD_KEY: priority,
        ISSUE_TYPE_FIELD_KEY: issue_type,
        RESOLUTION_FIELD_KEY: resolution,
        MILESTONE_FIELD_KEY: milestone,
        CATEGORY_FIELD_KEY: category,
        VERSION_FIELD_KEY: version,
        START_DATE_FIELD_KEY: start_date,
        DUE_DATE_FIELD_KEY: due_date,
        ESTIMATED_HOURS_FIELD_KEY: estimated_hours,
        ACTUAL_HOURS_FIELD_KEY: actual_hours,
        PARENT_ISSUE_ID_FIELD_KEY: parent_issue_id,
    }
    form = build_issue_fields(source, field_values, clear_fields)
    changed_fields = list(form)
    if entries and embed_images:
        comment = attachment_upload.embed_images(source, comment, entries)
    mentioned_comment = apply_mentions(source, comment, mention_user_ids)
    body = mentioned_comment.get_body()
    user_ids = mentioned_comment.get_user_ids()
    if body:
        form[COMMENT_KEY] = body
    if user_ids:
        form[NOTIFIED_USER_IDS_KEY] = user_ids
    if not form and not entries:
        raise Error(NOTHING_TO_UPDATE, "pass at least one field, a comment, attachments or clear_fields")
    update_issue = functools.partial(_update_issue, source, form, entries)
    results = api.run_in_parallel(checked_issue_keys, update_issue)
    parallel_outcome = api.split_results(checked_issue_keys, results)
    successes = parallel_outcome.get_successes()
    failures = parallel_outcome.get_failures()
    updated_issues = []
    for issue_key in successes:
        slim_issue_json = api.slim_issue(successes[issue_key])
        updated_issues.append(slim_issue_json)
    updated_count = len(successes)
    failed_count = len(failures)
    answer = {
        UPDATED_KEY: updated_count,
        FAILED_KEY: failed_count,
        FIELDS_KEY: changed_fields,
        ISSUES_KEY: updated_issues,
        FAILURES_KEY: failures,
    }
    if entries:
        answer[ATTACHED_KEY] = attachment_upload.list_filenames(entries)
    if user_ids:
        answer[NOTIFIED_KEY] = list_notified_names(source, user_ids)
    return answer


@mcp.tool()
@batch_in_order
def delete_issue(issue_keys: list[str], source: str = USE_DEFAULT_SOURCE) -> dict:
    """Delete one or more Backlog issues permanently.
    ⚠️ IRREVERSIBLE — confirm with user before calling.

    Args:
        issue_keys: Issue key or list of keys to delete, e.g. ['PROJECT-123']. Max 50.
        source: Source name from get_sources. Empty = default source.

    Returns:
        dict: {'deleted': int, 'failed': int, 'failures': {issue key: error message}}.
    """
    checked_issue_keys = require_keys(issue_keys)
    delete_one_issue = functools.partial(_delete_issue, source)
    results = api.run_in_parallel(checked_issue_keys, delete_one_issue)
    parallel_outcome = api.split_results(checked_issue_keys, results)
    successes = parallel_outcome.get_successes()
    failures = parallel_outcome.get_failures()
    deleted_count = len(successes)
    failed_count = len(failures)
    return {DELETED_KEY: deleted_count, FAILED_KEY: failed_count, FAILURES_KEY: failures}


def _list_issues(source: str, project_id: int, issue_filter: IssueFilter, sort: str, order: str, limit: int) -> dict:
    """Returns {'total', 'issues'}: the issues that match the filter, up to the limit, slimmed."""
    max_count = config.BACKLOG_API_CONFIG.limit_count(limit)
    issues = api.fetch_issues(source, project_id, issue_filter, sort, order, max_count)
    slim_issues = api.slim_each(issues, api.slim_issue)
    issue_count = len(slim_issues)
    return {TOTAL_KEY: issue_count, ISSUES_KEY: slim_issues}


def _read_issue(source: str, issue_key: str) -> dict:
    """Returns an issue's full record."""
    issue_endpoint = ISSUE_ENDPOINT.format(issue_key=issue_key)
    return api.get(source, issue_endpoint)


def _read_parent(source: str, issue_key: str) -> dict | None:
    """Returns the full record of an issue's parent, or None when the issue is not a sub-task."""
    issue_json = _read_issue(source, issue_key)
    parent_issue_id = issue_json.get(PARENT_ISSUE_ID_KEY)
    if not parent_issue_id:
        return None
    return _read_issue(source, parent_issue_id)


def _read_children(source: str, issue_key: str) -> list:
    """Returns every sub-task of an issue, a page at a time."""
    child_issues_endpoint = CHILD_ISSUES_ENDPOINT.format(issue_key=issue_key)
    page_size = config.BACKLOG_API_CONFIG.get_page_size()
    children = []
    offset = 0
    while True:
        parameters = {COUNT_KEY: page_size, OFFSET_KEY: offset}
        page = api.get(source, child_issues_endpoint, parameters)
        children.extend(page)
        # A short page is the last one.
        if len(page) < page_size:
            return children
        offset = offset + page_size


def _add_required_fields(source: str, form: dict) -> None:
    """Adds what Backlog requires of a new issue and the call did not give: a body, an issue type, a priority."""
    description_parameter = config.ISSUE_FIELDS[DESCRIPTION_FIELD_KEY].get_form_parameter()
    form.setdefault(description_parameter, EMPTY_DESCRIPTION)
    issue_type_parameter = config.ISSUE_FIELDS[ISSUE_TYPE_FIELD_KEY].get_form_parameter()
    if issue_type_parameter not in form:
        # The project's first issue type stands in for one not given.
        issue_types = api.read_metadata(source, ISSUE_TYPES_KIND_KEY)
        if not issue_types:
            raise Error(NO_ISSUE_TYPES)
        first_issue_type_json = issue_types[0]
        form[issue_type_parameter] = first_issue_type_json[ID_KEY]
    priority_parameter = config.ISSUE_FIELDS[PRIORITY_FIELD_KEY].get_form_parameter()
    if priority_parameter not in form:
        # Priority ids are the same in every space; only their names follow the API user's language.
        form[priority_parameter] = config.BACKLOG_API_CONFIG.get_normal_priority_id()


def _update_issue(source: str, form: dict, entries: list[StashEntry], issue_key: str) -> dict:
    """Sends one issue its whole change in one PATCH, with its own upload of the files, and returns the issue."""
    issue_form = dict(form)
    # Backlog takes a staged file once, so each issue gets an upload of its own.
    if entries:
        issue_form[ATTACHMENT_IDS_KEY] = attachment_upload.upload(source, entries)
    issue_endpoint = ISSUE_ENDPOINT.format(issue_key=issue_key)
    return api.patch(source, issue_endpoint, issue_form)


def _delete_issue(source: str, issue_key: str) -> dict:
    """Deletes one issue, and returns it."""
    issue_endpoint = ISSUE_ENDPOINT.format(issue_key=issue_key)
    return api.delete(source, issue_endpoint)
