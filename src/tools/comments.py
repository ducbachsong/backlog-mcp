"""comments.py: the tools that read, post, edit and delete issue comments.

add_comment can carry field changes and a real Backlog mention in the same request as the comment itself.
"""

import functools
from typing import Literal, Optional

from .. import api, attachment_upload, config
from ..api import USE_DEFAULT_SOURCE
from ..api.endpoints import ISSUE_COMMENT_ENDPOINT, ISSUE_COMMENTS_ENDPOINT, ISSUE_ENDPOINT
from ..app import mcp
from ..batch import batch_in_order, batch_in_parallel
from ..issue_keys import check_issue_key, require_keys
from ..issue_fields import apply_mentions, build_issue_fields, list_notified_names
from ..json_names import (
    ACTUAL_HOURS_FIELD_KEY, ASSIGNEE_FIELD_KEY, ATTACHED_KEY, ATTACHMENT_IDS_KEY, ATTACHMENTS_KEY, CATEGORY_FIELD_KEY,
    COMMENT_ID_KEY, COMMENT_KEY, COMMENTS_KEY, CONTENT_KEY, DELETE_TEXT, DUE_DATE_FIELD_KEY, ESTIMATED_HOURS_FIELD_KEY,
    FIELDS_CHANGED_KEY, ID_KEY, ISSUE_KEY_KEY, MILESTONE_FIELD_KEY, NOTIFIED_KEY, NOTIFIED_USER_IDS_KEY,
    PRIORITY_FIELD_KEY, RESOLUTION_FIELD_KEY, START_DATE_FIELD_KEY, STATUS_FIELD_KEY, TOTAL_KEY, UPDATE_TEXT,
    VERSION_FIELD_KEY,
)
from ..structures.error import REQUIRED, Error

# The argument an error names when a comment would be empty.
CONTENT_ARGUMENT = "content"


@mcp.tool()
@batch_in_parallel
def get_comments(issue_keys: list[str], source: str = USE_DEFAULT_SOURCE, last_n: int = 0) -> dict:
    """Read comments of one or many issues. Several issues are fetched in parallel.

    Args:
        issue_keys: Issue key or list of keys, e.g. ['PROJECT-123']. Max 50.
        source: Source name from get_sources. Empty = default source.
        last_n: 0 (default) = every comment, oldest first, with full bodies.
                N > 0 = only the N newest comments per issue, slimmed
                (id / author / created / body truncated to 300 chars).

    Every comment that attached files carries 'attachments': [{'id', 'name'}] —
    pass the comment id to get_attachments(comment_id=..., save=True) to copy them.

    Returns:
        dict: {'total': number of issues, 'comments': {issue key: [comments]}}.
        A failed key maps to {'error': message}.
    """
    checked_issue_keys = require_keys(issue_keys)
    # Zero or a negative number means every comment, with full bodies.
    if last_n > 0:
        comments_by_key = _read_recent_comments(source, checked_issue_keys, last_n)
    else:
        comments_by_key = _read_all_comments(source, checked_issue_keys)
    issue_count = len(checked_issue_keys)
    return {TOTAL_KEY: issue_count, COMMENTS_KEY: comments_by_key}


@mcp.tool()
@batch_in_order
def add_comment(issue_key: str, content: str, source: str = USE_DEFAULT_SOURCE, mention_user_ids: Optional[list[int]] = None, status: str = "", assignee: str = "", priority: str = "", resolution: str = "", milestone: str = "", category: str = "", version: str = "", start_date: str = "", due_date: str = "", estimated_hours: Optional[float] = None, actual_hours: Optional[float] = None, clear_fields: str = "", attachments: Optional[list[str]] = None, embed_images: bool = True) -> dict:
    """Post a comment on an issue, optionally mentioning users AND changing ticket
    fields in the very same request.

    Mentions: pass mention_user_ids and the users are really notified (bell +
    email) with a highlighted mention, exactly like typing '@' in the Backlog UI.
    A hand-typed '@Name' alone is plain text and notifies nobody.

    Fields: any of 状態 / 担当者 / 優先度 / マイルストーン / カテゴリー / 発生バージョン /
    開始日 / 期限日 / 予定時間 / 実績時間 / 完了理由 given here are applied together with
    the comment in one PATCH, so 課題の変更履歴 records a single entry instead of one
    per field. With no field arguments this is a plain comment POST.

    Files: `attachments` are attached by the same comment. To copy a comment
    with its images from another ticket: get_comments → get_attachments(
    comment_id=..., save=True) → add_comment(content=<copied text>,
    attachments=[handles]).
    ⚠️ CONFIRM WITH USER — show the comment, the files, the field changes and who
    gets notified.

    Args:
        issue_key: Issue key, e.g. 'PROJECT-123'.
        content: Comment body (Backlog Markdown). Write '@Display Name' where a
                 mention belongs, or omit it — mentions are prepended then.
        source: Source name from get_sources. Empty = default source.
        mention_user_ids: User ids to mention and notify, from
                          get_project_metadata (kinds='users'). Empty = notify nobody.
        status: 状態 — name or id.
        assignee: 担当者 — member name or user id.
        priority: 優先度 — name or id.
        resolution: 完了理由 — name or id.
        milestone: マイルストーン — name(s) or id(s), comma-separated.
        category: カテゴリー — name(s) or id(s), comma-separated.
        version: 発生バージョン — name(s) or id(s), comma-separated.
        start_date: 開始日 (YYYY-MM-DD).
        due_date: 期限日 (YYYY-MM-DD).
        estimated_hours: 予定時間 in hours.
        actual_hours: 実績時間 in hours.
        clear_fields: Comma-separated fields to blank out — see update_issues.
        attachments: Files to attach — stash handles ('f1', from get_attachments
                     save=True or manage_files) and/or local file paths inside the
                     upload allowlist.
        embed_images: True (default) = image files not already referenced in
                      the text are appended as inline images, so they show in
                      the comment instead of only in the file list.

    Returns:
        dict: {'issueKey', 'commentId', 'content': the posted body,
               'notified': [user names], 'fieldsChanged': [Backlog params],
               'attached': [file names]}.
        'commentId' is null when field changes were included, because Backlog's
        update endpoint returns the issue rather than the new comment — read it
        back with get_comments if you need the id.
        Returns {'error': ...} if a name cannot be resolved, a file ref is bad,
        or a mentioned user is not a project member (the error then lists the
        valid members). Nothing is posted in that case.
    """
    checked_issue_key = check_issue_key(issue_key)
    # Every attachment is checked before anything is written.
    entries = attachment_upload.prepare(attachments)
    if not content and not mention_user_ids and not entries:
        raise Error(REQUIRED, CONTENT_ARGUMENT)
    field_values = {
        STATUS_FIELD_KEY: status,
        ASSIGNEE_FIELD_KEY: assignee,
        PRIORITY_FIELD_KEY: priority,
        RESOLUTION_FIELD_KEY: resolution,
        MILESTONE_FIELD_KEY: milestone,
        CATEGORY_FIELD_KEY: category,
        VERSION_FIELD_KEY: version,
        START_DATE_FIELD_KEY: start_date,
        DUE_DATE_FIELD_KEY: due_date,
        ESTIMATED_HOURS_FIELD_KEY: estimated_hours,
        ACTUAL_HOURS_FIELD_KEY: actual_hours,
    }
    form = build_issue_fields(source, field_values, clear_fields)
    if entries and embed_images:
        content = attachment_upload.embed_images(source, content, entries)
    mentioned_comment = apply_mentions(source, content, mention_user_ids)
    body = mentioned_comment.get_body()
    user_ids = mentioned_comment.get_user_ids()
    attachment_ids = attachment_upload.upload(source, entries)
    if form:
        comment_id = _post_comment_with_fields(source, checked_issue_key, form, body, user_ids, attachment_ids)
    else:
        comment_id = _post_comment(source, checked_issue_key, body, user_ids, attachment_ids)
    notified_names = list_notified_names(source, user_ids)
    changed_fields = list(form)
    attached_names = attachment_upload.list_filenames(entries)
    return {
        ISSUE_KEY_KEY: checked_issue_key,
        COMMENT_ID_KEY: comment_id,
        CONTENT_KEY: body,
        NOTIFIED_KEY: notified_names,
        FIELDS_CHANGED_KEY: changed_fields,
        ATTACHED_KEY: attached_names,
    }


@mcp.tool()
@batch_in_order
def manage_comment(issue_key: str, comment_id: int, action: Literal[UPDATE_TEXT, DELETE_TEXT], content: str = "", source: str = USE_DEFAULT_SOURCE) -> dict:
    """Edit or delete an existing comment on an issue.
    ⚠️ CONFIRM WITH USER — deleting a comment is IRREVERSIBLE.

    Args:
        issue_key: Issue key containing the comment, e.g. 'PROJECT-123'.
        comment_id: Comment id from get_comments.
        action: 'update' to replace the text, 'delete' to remove the comment.
        content: New comment text. Required for action='update', ignored otherwise.
        source: Source name from get_sources. Empty = default source.

    Returns:
        dict: the updated or deleted comment as returned by Backlog,
        or {'error': message} when content is missing.
    """
    checked_issue_key = check_issue_key(issue_key)
    comment_endpoint = ISSUE_COMMENT_ENDPOINT.format(issue_key=checked_issue_key, comment_id=comment_id)
    if action == DELETE_TEXT:
        return api.delete(source, comment_endpoint)
    if not content:
        raise Error(REQUIRED, CONTENT_ARGUMENT, "for action='update'")
    return api.patch(source, comment_endpoint, {CONTENT_KEY: content})


def _read_recent_comments(source: str, issue_keys: list[str], last_n: int) -> dict:
    """Returns each issue's newest comments, slimmed, by issue key."""
    count = config.BACKLOG_API_CONFIG.limit_count(last_n)
    fetch_comments = functools.partial(api.fetch_recent_comments, source, count=count)
    return api.run_in_parallel(issue_keys, fetch_comments)


def _read_all_comments(source: str, issue_keys: list[str]) -> dict:
    """Returns every comment of each issue, oldest first, by issue key, each with the files it attached."""
    fetch_comments = functools.partial(api.fetch_all_comments, source)
    comments_by_key = api.run_in_parallel(issue_keys, fetch_comments)
    for issue_key in issue_keys:
        comments = comments_by_key[issue_key]
        # A key that failed holds {'error': message} instead of its comments.
        if not isinstance(comments, list):
            continue
        for comment_json in comments:
            comment_json[ATTACHMENTS_KEY] = api.list_comment_attachments(comment_json)
    return comments_by_key


def _post_comment_with_fields(source: str, issue_key: str, form: dict, body: str, user_ids: list[int], attachment_ids: list[int]) -> int | None:
    """Sends the comment and the field changes in one PATCH, and returns the comment's id when Backlog gives it."""
    issue_form = dict(form)
    issue_form[COMMENT_KEY] = body
    _add_notifications_and_files(issue_form, user_ids, attachment_ids)
    issue_endpoint = ISSUE_ENDPOINT.format(issue_key=issue_key)
    issue_json = api.patch(source, issue_endpoint, issue_form)
    # Backlog's update answers with the issue, which carries the new comment only sometimes.
    comment_json = issue_json.get(COMMENT_KEY)
    if not isinstance(comment_json, dict):
        return None
    return comment_json.get(ID_KEY)


def _post_comment(source: str, issue_key: str, body: str, user_ids: list[int], attachment_ids: list[int]) -> int | None:
    """Posts a plain comment, and returns its id."""
    comment_form = {CONTENT_KEY: body}
    _add_notifications_and_files(comment_form, user_ids, attachment_ids)
    comments_endpoint = ISSUE_COMMENTS_ENDPOINT.format(issue_key=issue_key)
    comment_json = api.post(source, comments_endpoint, comment_form)
    return comment_json.get(ID_KEY)


def _add_notifications_and_files(form: dict, user_ids: list[int], attachment_ids: list[int]) -> None:
    """Adds the users to notify and the staged files to attach to a comment's form, when there are any."""
    if user_ids:
        form[NOTIFIED_USER_IDS_KEY] = user_ids
    if attachment_ids:
        form[ATTACHMENT_IDS_KEY] = attachment_ids
