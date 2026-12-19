"""json_trimming.py: cuts Backlog's long answers down to the fields worth putting in the model's context.

Backlog returns deeply nested objects. These functions flatten them, turning nested records into their names and
cutting free text to the lengths in configs/server_config.json.
"""

from typing import Callable

from .. import config
from ..json_names import (
    ACTUAL_HOURS_KEY, ALREADY_READ_KEY, ASSIGNEE_KEY, ATTACHMENT_INFO_KEY, ATTACHMENT_TEXT, ATTACHMENTS_KEY, AUTHOR_KEY,
    CATEGORY_KEY, CHANGE_LOG_KEY, CONTENT_KEY, CREATED_KEY, CREATED_USER_KEY, DUE_DATE_KEY, ESTIMATED_HOURS_KEY,
    FIELD_KEY, ID_KEY, ISSUE_KEY, ISSUE_KEY_KEY, ISSUE_SUMMARY_KEY, ISSUE_TYPE_KEY, KEY_ID_KEY, MILESTONE_KEY, NAME_KEY,
    NEW_VALUE_KEY, PARENT_ISSUE_ID_KEY, PRIORITY_KEY, PROJECT_KEY, PROJECT_KEY_KEY, REASON_KEY, RESOLUTION_KEY,
    SENDER_KEY, START_DATE_KEY, STATUS_KEY, SUMMARY_KEY, TAGS_KEY, TYPE_KEY, UPDATED_KEY, VERSION_KEY, VERSIONS_KEY,
)


def slim_each(objects: list, slim: Callable[[dict], dict]) -> list:
    """Returns each of Backlog's objects cut down by the given slim function, in order."""
    slim_objects = []
    for object_json in objects:
        slim_object_json = slim(object_json)
        slim_objects.append(slim_object_json)
    return slim_objects


def slim_issue(issue_json: dict) -> dict:
    """Returns an issue as a flat dict for a listing: nested records become their names, lists of them name lists."""
    return {
        ISSUE_KEY_KEY: issue_json.get(ISSUE_KEY_KEY),
        SUMMARY_KEY: issue_json.get(SUMMARY_KEY),
        STATUS_KEY: _read_name(issue_json, STATUS_KEY),
        ISSUE_TYPE_KEY: _read_name(issue_json, ISSUE_TYPE_KEY),
        PRIORITY_KEY: _read_name(issue_json, PRIORITY_KEY),
        RESOLUTION_KEY: _read_name(issue_json, RESOLUTION_KEY),
        ASSIGNEE_KEY: _read_name(issue_json, ASSIGNEE_KEY),
        CREATED_USER_KEY: _read_name(issue_json, CREATED_USER_KEY),
        CATEGORY_KEY: _read_names(issue_json, CATEGORY_KEY),
        MILESTONE_KEY: _read_names(issue_json, MILESTONE_KEY),
        VERSION_KEY: _read_names(issue_json, VERSIONS_KEY),
        PARENT_ISSUE_ID_KEY: issue_json.get(PARENT_ISSUE_ID_KEY),
        CREATED_KEY: issue_json.get(CREATED_KEY),
        UPDATED_KEY: issue_json.get(UPDATED_KEY),
        START_DATE_KEY: issue_json.get(START_DATE_KEY),
        DUE_DATE_KEY: issue_json.get(DUE_DATE_KEY),
        ESTIMATED_HOURS_KEY: issue_json.get(ESTIMATED_HOURS_KEY),
        ACTUAL_HOURS_KEY: issue_json.get(ACTUAL_HOURS_KEY),
    }


def list_comment_attachments(comment_json: dict) -> list[dict]:
    """Returns the files a comment attached, each as {'id', 'name'}, with ids get_attachments takes."""
    # Backlog keeps a comment's files as the issue's attachments; the comment points at them only through its change
    # log. An entry with an empty new value records a removal, so it is skipped.
    attachments = []
    change_logs = comment_json.get(CHANGE_LOG_KEY) or []
    for change_log_json in change_logs:
        attachment_info_json = change_log_json.get(ATTACHMENT_INFO_KEY) or {}
        is_attachment = change_log_json.get(FIELD_KEY) == ATTACHMENT_TEXT
        attachment_id = attachment_info_json.get(ID_KEY)
        new_value = change_log_json.get(NEW_VALUE_KEY)
        if is_attachment and attachment_id and new_value:
            attachment_name = attachment_info_json.get(NAME_KEY) or new_value
            attachments.append({ID_KEY: attachment_id, NAME_KEY: attachment_name})
    return attachments


def slim_comment(comment_json: dict) -> dict:
    """Returns a comment as its id, author, time and cut body; 'attachments' is there only when it attached files."""
    server_config = config.SERVER_CONFIG
    created = comment_json.get(CREATED_KEY) or ""
    content = comment_json.get(CONTENT_KEY) or ""
    author = _read_name(comment_json, CREATED_USER_KEY) or ""
    slim_comment_json = {
        ID_KEY: comment_json.get(ID_KEY),
        AUTHOR_KEY: author,
        CREATED_KEY: created[:server_config.get_comment_time_length()],
        CONTENT_KEY: content[:server_config.get_comment_text_length()],
    }
    attachments = list_comment_attachments(comment_json)
    if attachments:
        slim_comment_json[ATTACHMENTS_KEY] = attachments
    return slim_comment_json


def slim_wiki(wiki_json: dict) -> dict:
    """Returns a wiki page as a flat dict for a listing, with its body cut."""
    content = wiki_json.get(CONTENT_KEY) or ""
    wiki_text_length = config.SERVER_CONFIG.get_wiki_text_length()
    return {
        ID_KEY: wiki_json.get(ID_KEY),
        NAME_KEY: wiki_json.get(NAME_KEY),
        TAGS_KEY: _read_names(wiki_json, TAGS_KEY),
        CONTENT_KEY: content[:wiki_text_length],
        CREATED_USER_KEY: _read_name(wiki_json, CREATED_USER_KEY),
        CREATED_KEY: wiki_json.get(CREATED_KEY),
        UPDATED_KEY: wiki_json.get(UPDATED_KEY),
    }


def slim_activity(activity_json: dict) -> dict:
    """Returns an activity as a one-line flat dict, with its summary cut."""
    content_json = activity_json.get(CONTENT_KEY) or {}
    summary = content_json.get(SUMMARY_KEY) or content_json.get(KEY_ID_KEY) or ""
    summary_text = str(summary)
    project_json = activity_json.get(PROJECT_KEY) or {}
    created_user = _read_name(activity_json, CREATED_USER_KEY) or ""
    activity_summary_length = config.SERVER_CONFIG.get_activity_summary_length()
    return {
        ID_KEY: activity_json.get(ID_KEY),
        TYPE_KEY: activity_json.get(TYPE_KEY),
        PROJECT_KEY: project_json.get(PROJECT_KEY_KEY, ""),
        SUMMARY_KEY: summary_text[:activity_summary_length],
        CREATED_USER_KEY: created_user,
        CREATED_KEY: activity_json.get(CREATED_KEY),
    }


def slim_notification(notification_json: dict) -> dict:
    """Returns a notification as its id, whether it was read, why it was sent, its issue and its sender."""
    issue_json = notification_json.get(ISSUE_KEY) or {}
    sender = _read_name(notification_json, SENDER_KEY) or ""
    return {
        ID_KEY: notification_json.get(ID_KEY),
        ALREADY_READ_KEY: notification_json.get(ALREADY_READ_KEY),
        REASON_KEY: notification_json.get(REASON_KEY),
        ISSUE_KEY_KEY: issue_json.get(ISSUE_KEY_KEY, ""),
        ISSUE_SUMMARY_KEY: issue_json.get(SUMMARY_KEY, ""),
        SENDER_KEY: sender,
        CREATED_KEY: notification_json.get(CREATED_KEY),
    }


def _read_name(object_json: dict, key: str) -> str:
    """Returns the name of the record under a key, or None when there is none."""
    record_json = object_json.get(key) or {}
    return record_json.get(NAME_KEY)


def _read_names(object_json: dict, key: str) -> list:
    """Returns the names of the records in the list under a key."""
    records = object_json.get(key) or []
    names = []
    for record_json in records:
        name = record_json.get(NAME_KEY)
        names.append(name)
    return names
