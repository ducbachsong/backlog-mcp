"""issue_fields.py: turns the ticket fields the tools take, as names, into what Backlog takes, as ids.

`build_issue_fields` gathers every field a call sets into one form, so update_issues and add_comment send one PATCH,
and Backlog records one entry in the issue's history instead of one for each field. The same module makes a search's
filter from names, and turns mentions into the tokens that notify users.
"""

from . import api, config
from .json_names import (
    CATEGORY_FIELD_KEY, ID_KEY, ISSUE_TYPE_FIELD_KEY, MILESTONE_FIELD_KEY, NAME_KEY, PRIORITY_FIELD_KEY,
    USERS_KIND_KEY,
)
from .structures.error import CANNOT_CLEAR, NOT_PROJECT_MEMBER, UNKNOWN_VALUE, Error
from .structures.issue_filter import IssueFilter
from .structures.mentioned_comment import MentionedComment

# What separates the names in clear_fields and in a status filter.
LIST_SEPARATOR = ","
# The value Backlog clears a single-value field with.
CLEARED_VALUE = ""
# The value Backlog clears a field with several values with.
CLEARED_VALUES = [""]
# The status filter that matches every status.
ALL_STATUSES_TEXT = "all"
# What separates the mention tokens put before a body, and what separates them from it.
TOKEN_SEPARATOR = " "
LINE_BREAK = "\n"


def build_issue_fields(source_name: str, field_values: dict, clear_fields: str = "") -> dict:
    """Returns the Backlog form that sets the fields given and clears the fields named; empty when there is nothing."""
    # Which fields there are, the parameter each is sent as, and which can be cleared come from issue_fields.json.
    form = {}
    for field_name in field_values:
        value = field_values[field_name]
        if not _is_given(value):
            continue
        issue_field = config.ISSUE_FIELDS[field_name]
        form_parameter = issue_field.get_form_parameter()
        form[form_parameter] = _find_form_value(source_name, field_name, value)
    _add_cleared_fields(form, clear_fields)
    return form


def apply_mentions(source_name: str, content: str, mention_user_ids) -> MentionedComment:
    """Returns the comment with each user mentioned so Backlog notifies them; an id not of a member raises an error."""
    user_ids = read_user_ids(mention_user_ids)
    if not user_ids:
        return _make_mentioned_comment(content, [])
    users = api.read_metadata(source_name, USERS_KIND_KEY)
    user_names = _map_user_names(users)
    unknown_ids = []
    for user_id in user_ids:
        if user_id not in user_names:
            unknown_ids.append(user_id)
    if unknown_ids:
        members = _list_members(users)
        raise Error(NOT_PROJECT_MEMBER, unknown_ids, f"members: {members}")
    # Backlog shows '<@U{id}>' as a mention and notifies the user; a typed '@Name' is plain text that notifies nobody.
    # A '@Name' already in the body becomes the token where it stands, so the wording stays; the other tokens go on a
    # line of their own before the body.
    body = content
    tokens_to_add = []
    for user_id in user_ids:
        token = f"<@U{user_id}>"
        if token in body:
            continue
        typed_mention = f"@{user_names[user_id]}"
        if typed_mention in body:
            body = body.replace(typed_mention, token, 1)
        else:
            tokens_to_add.append(token)
    if tokens_to_add:
        token_line = TOKEN_SEPARATOR.join(tokens_to_add)
        body = _join_lines(token_line, body)
    return _make_mentioned_comment(body, user_ids)


def read_user_ids(mention_user_ids) -> list[int]:
    """Returns the user ids to mention or notify as integers, without empty ones."""
    if not mention_user_ids:
        return []
    user_ids = []
    for mention_user_id in mention_user_ids:
        if mention_user_id:
            user_id = int(mention_user_id)
            user_ids.append(user_id)
    return user_ids


def list_notified_names(source_name: str, user_ids: list[int]) -> list:
    """Returns the names of the users a write notified, or a user's id when they are not a member."""
    if not user_ids:
        return []
    users = api.read_metadata(source_name, USERS_KIND_KEY)
    user_names = _map_user_names(users)
    notified_names = []
    for user_id in user_ids:
        notified_name = user_names.get(user_id, user_id)
        notified_names.append(notified_name)
    return notified_names


def make_issue_filter(source_name: str, status: str, assignee: str, created_by: str, issue_type: str, priority: str, category: str, milestone: str) -> IssueFilter:
    """Returns a search filter with the ids of the names given; an empty name filters nothing."""
    status_ids = _find_status_ids(status)
    assignee_ids = api.find_user_ids(source_name, assignee)
    created_user_ids = api.find_user_ids(source_name, created_by)
    issue_type_ids = _find_field_option_ids(source_name, ISSUE_TYPE_FIELD_KEY, issue_type)
    priority_ids = _find_field_option_ids(source_name, PRIORITY_FIELD_KEY, priority)
    category_ids = _find_field_option_ids(source_name, CATEGORY_FIELD_KEY, category)
    milestone_ids = _find_field_option_ids(source_name, MILESTONE_FIELD_KEY, milestone)
    issue_filter = IssueFilter()
    issue_filter.set_status_ids(status_ids)
    issue_filter.set_assignee_ids(assignee_ids)
    issue_filter.set_created_user_ids(created_user_ids)
    issue_filter.set_issue_type_ids(issue_type_ids)
    issue_filter.set_priority_ids(priority_ids)
    issue_filter.set_category_ids(category_ids)
    issue_filter.set_milestone_ids(milestone_ids)
    return issue_filter


def _is_given(value) -> bool:
    """Whether a field value asks for a change: None, empty text and the id 0 leave a field alone."""
    if value is None or value == "":
        return False
    # The hours are floats, where 0.0 is a real value; only an integer 0 is the "no id" default.
    is_id = isinstance(value, int) and not isinstance(value, bool)
    is_no_id = is_id and value == 0
    return not is_no_id


def _find_form_value(source_name: str, field_name: str, value):
    """Returns what a field's value is sent as: the value as it is, the id it names, or the ids of a list of names."""
    issue_field = config.ISSUE_FIELDS[field_name]
    if issue_field.get_metadata_kind() is None:
        return value
    # A field with several values is sent as a repeated parameter, so it takes a list.
    if issue_field.get_has_many_values():
        return api.find_field_ids(source_name, field_name, value)
    return api.find_field_id(source_name, field_name, value)


def _add_cleared_fields(form: dict, clear_fields: str) -> None:
    """Adds the blank value of each field clear_fields names, unless the form already sets that field."""
    field_names = _split_names(clear_fields)
    clearable_fields = _list_clearable_fields()
    for field_name in field_names:
        if field_name not in clearable_fields:
            raise Error(CANNOT_CLEAR, f"{field_name!r}", f"clearable: {clearable_fields}")
        issue_field = config.ISSUE_FIELDS[field_name]
        form_parameter = issue_field.get_form_parameter()
        # A new value given for the same field wins over clearing it.
        if form_parameter in form:
            continue
        if issue_field.get_has_many_values():
            form[form_parameter] = CLEARED_VALUES
        else:
            form[form_parameter] = CLEARED_VALUE


def _split_names(names: str) -> list[str]:
    """Returns the names of a comma-separated list, without spaces around them or empty ones."""
    if not names:
        return []
    split_names = []
    parts = names.split(LIST_SEPARATOR)
    for part in parts:
        name = part.strip()
        if name:
            split_names.append(name)
    return split_names


def _list_clearable_fields() -> list[str]:
    """Returns the ticket fields clear_fields may name."""
    clearable_fields = []
    for field_name in config.ISSUE_FIELDS:
        issue_field = config.ISSUE_FIELDS[field_name]
        if issue_field.get_can_clear():
            clearable_fields.append(field_name)
    return clearable_fields


def _make_mentioned_comment(body: str, user_ids: list[int]) -> MentionedComment:
    """Returns a comment with its body and the users it notifies."""
    mentioned_comment = MentionedComment()
    mentioned_comment.set_body(body)
    mentioned_comment.set_user_ids(user_ids)
    return mentioned_comment


def _map_user_names(users: list) -> dict:
    """Returns each project member's name by their user id."""
    user_names = {}
    for user_json in users:
        user_id = user_json[ID_KEY]
        user_names[user_id] = user_json[NAME_KEY]
    return user_names


def _list_members(users: list) -> list[str]:
    """Returns each project member as 'name (id N)', for an error to list."""
    members = []
    for user_json in users:
        user_name = user_json[NAME_KEY]
        user_id = user_json[ID_KEY]
        members.append(f"{user_name} (id {user_id})")
    return members


def _join_lines(first_line: str, body: str) -> str:
    """Returns the line with the body on the lines after it, or the line alone when the body is empty."""
    if not body:
        return first_line
    return first_line + LINE_BREAK + body


def _find_status_ids(status: str) -> list | None:
    """Returns the ids of a comma-separated list of status names, whatever the case; None for no filter or 'all'."""
    known_status_ids = config.BACKLOG_API_CONFIG.get_status_ids()
    lower_status = status.lower()
    status_names = _split_names(lower_status)
    if not status_names or ALL_STATUSES_TEXT in status_names:
        return None
    # An unknown name is an error: leaving it out would drop the filter and match every issue.
    unknown_names = []
    for status_name in status_names:
        if status_name not in known_status_ids:
            unknown_names.append(status_name)
    if unknown_names:
        valid_names = list(known_status_ids)
        raise Error(UNKNOWN_VALUE, f"status {unknown_names}", f"valid: {valid_names} or 'all'")
    status_ids = []
    for status_name in status_names:
        status_ids.append(known_status_ids[status_name])
    return status_ids


def _find_field_option_ids(source_name: str, field_name: str, name: str) -> list | None:
    """Returns the ids of a ticket field's options whose name holds the text, for a search filter."""
    issue_field = config.ISSUE_FIELDS[field_name]
    metadata_kind = issue_field.get_metadata_kind()
    return api.find_option_ids(source_name, metadata_kind, name)
