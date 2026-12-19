"""Tools: reading and posting issue comments.

`add_comment` can carry field changes and a real Backlog mention in the same
request as the comment itself.
"""

import functools
from typing import Literal, Optional

from ..app import mcp
from ..batch import batch_in_order, batch_in_parallel
from .. import api, attach, config
from ..api import USE_DEFAULT_SOURCE
from ..common import check_issue_key, normalize_keys
from ..fields import apply_mentions, build_issue_fields
from ..json_names import (
    ACTUAL_HOURS_FIELD_KEY, ASSIGNEE_FIELD_KEY, CATEGORY_FIELD_KEY, DUE_DATE_FIELD_KEY,
    ESTIMATED_HOURS_FIELD_KEY, MILESTONE_FIELD_KEY, PRIORITY_FIELD_KEY,
    RESOLUTION_FIELD_KEY, START_DATE_FIELD_KEY, STATUS_FIELD_KEY, VERSION_FIELD_KEY,
)
from ..structures.error import REQUIRED, UNKNOWN_VALUE, Error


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
    keys = normalize_keys(issue_keys)
    if not keys:
        raise Error(REQUIRED, "issue_keys")

    recent_only = last_n > 0  # 0 or negative = every comment, full bodies
    if recent_only:
        page_size = config.BACKLOG_API_CONFIG.get_page_size()
        fetch = functools.partial(api.fetch_recent_comments, source, count=min(int(last_n), page_size))
    else:
        fetch = functools.partial(api.fetch_all_comments, source)

    results = api.run_in_parallel(keys, fetch)
    if not recent_only:
        for thread in results.values():
            for c in thread if isinstance(thread, list) else []:
                c["attachments"] = api.list_comment_attachments(c)
    return {"total": len(keys), "comments": {k: results.get(k, []) for k in keys}}


@mcp.tool()
@batch_in_order
def add_comment(
    issue_key: str,
    content: str,
    source: str = USE_DEFAULT_SOURCE,
    mention_user_ids: Optional[list[int]] = None,
    status: str = "",
    assignee: str = "",
    priority: str = "",
    resolution: str = "",
    milestone: str = "",
    category: str = "",
    version: str = "",
    start_date: str = "",
    due_date: str = "",
    estimated_hours: Optional[float] = None,
    actual_hours: Optional[float] = None,
    clear_fields: str = "",
    attachments: Optional[list[str]] = None,
    embed_images: bool = True,
) -> dict:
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
    issue_key = check_issue_key(issue_key)
    files = attach.prepare(attachments)
    if not content and not mention_user_ids and not files:
        raise Error(REQUIRED, "content")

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
    fields = build_issue_fields(source, field_values, clear_fields)

    if files and embed_images:
        content = attach.embed_images(source, content, files)
    mentioned = apply_mentions(source, content, mention_user_ids)
    body = mentioned.get_body()
    ids = mentioned.get_user_ids()
    file_ids = attach.upload(source, files) if files else []

    if fields:
        # One PATCH carries the comment, the mention and every field change.
        data = dict(fields, comment=body)
        if ids:
            data["notifiedUserId[]"] = ids
        if file_ids:
            data["attachmentId[]"] = file_ids
        res = api.patch(source, f"/issues/{issue_key}", data)
        posted = (res.get("comment") or {}) if isinstance(res.get("comment"), dict) else {}
        comment_id = posted.get("id")
    else:
        data = {"content": body}
        if ids:
            data["notifiedUserId[]"] = ids
        if file_ids:
            data["attachmentId[]"] = file_ids
        res = api.post(source, f"/issues/{issue_key}/comments", data)
        comment_id = res.get("id")

    by_id = {u["id"]: u["name"] for u in api.read_metadata(source, "users")} if ids else {}
    return {
        "issueKey":      issue_key,
        "commentId":     comment_id,
        "content":       body,
        "notified":      [by_id.get(i, i) for i in ids],
        "fieldsChanged": list(fields.keys()),
        "attached":      attach.list_filenames(files),
    }


@mcp.tool()
@batch_in_order
def manage_comment(
    issue_key: str,
    comment_id: int,
    action: Literal["update", "delete"],
    content: str = "",
    source: str = USE_DEFAULT_SOURCE,
) -> dict:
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
        or {'error': message} for an unknown action or missing content.
    """
    issue_key = check_issue_key(issue_key)
    if action == "update":
        if not content:
            raise Error(REQUIRED, "content", "for action='update'")
        return api.patch(source, f"/issues/{issue_key}/comments/{comment_id}", {"content": content})
    if action == "delete":
        return api.delete(source, f"/issues/{issue_key}/comments/{comment_id}")
    raise Error(UNKNOWN_VALUE, f"action {action!r}", "valid: update, delete")
