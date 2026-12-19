"""Turning human-friendly ticket field values into Backlog form bodies.

This is the heart of the "one request per change" behaviour: `build_issue_fields`
collects every field the caller supplied into a single dict, so `update_issues`
and `add_comment` can send one PATCH and have Backlog record one entry in the
issue history instead of one per field.
"""

from . import api, config
from .json_names import CATEGORY_FIELD_KEY, ISSUE_TYPE_FIELD_KEY, MILESTONE_FIELD_KEY, PRIORITY_FIELD_KEY
from .structures.error import CANNOT_CLEAR, NOT_PROJECT_MEMBER, UNKNOWN_VALUE, Error
from .structures.mentioned_comment import MentionedComment


def build_issue_fields(source: str, field_values: dict, clear_fields: str = "") -> dict:
    """Translate human-friendly ticket field values into a Backlog form body.

    Which fields there are, the parameter Backlog takes each under, and which
    can be cleared come from configs/issue_fields.json. Names are resolved to
    ids via api.find_field_id, so callers may pass either. A value that
    asks for no change is omitted from the result, which is what makes a
    single PATCH able to carry "only what changed".

    Input:
        source: Source name. Empty = default source.
        field_values: {field name: value as the tool got it}. None, '' and the
            id 0 leave a field alone; for the hours, 0.0 is a real value.
        clear_fields: Comma-separated names of fields that can be cleared.
    Output:
        dict of Backlog form params, ready for api.post / api.patch. Empty when nothing
        was supplied.
    Raises:
        Error when a name cannot be resolved (message lists valid names).
    """
    data: dict = {}
    for field_name in field_values:
        value = field_values[field_name]
        if not _is_given(value):
            continue
        issue_field = config.ISSUE_FIELDS[field_name]
        param = issue_field.get_form_parameter()
        if issue_field.get_metadata_kind() is None:
            data[param] = value
        elif issue_field.get_has_many_values():
            # Backlog expects repeated params.
            data[param] = api.find_field_ids(source, field_name, value)
        else:
            data[param] = api.find_field_id(source, field_name, value)

    # Explicit clears win over "unchanged", but never over an explicit new value.
    clearable = [name for name in config.ISSUE_FIELDS if config.ISSUE_FIELDS[name].get_can_clear()]
    for name in [c.strip() for c in (clear_fields or "").split(",") if c.strip()]:
        if name not in clearable:
            raise Error(CANNOT_CLEAR, repr(name), f"clearable: {clearable}")
        issue_field = config.ISSUE_FIELDS[name]
        param = issue_field.get_form_parameter()
        # Backlog blanks a single-value field with '' and a list field with [''].
        blank = [""] if issue_field.get_has_many_values() else ""
        if param not in data:
            data[param] = blank

    return data


def _is_given(value) -> bool:
    """Whether a field value asks for a change: None, empty text and the id 0 leave a field alone."""
    if value is None or value == "":
        return False
    # The hours are floats, where 0.0 is a real value; only an integer 0 is the "no id" default.
    is_id = isinstance(value, int) and not isinstance(value, bool)
    return not (is_id and value == 0)


def apply_mentions(source: str, content: str, mention_user_ids) -> MentionedComment:
    """Rewrite a comment body so the named users are really mentioned and notified.

    Backlog renders '<@U{userId}>' as a highlighted mention; a hand-typed
    '@Name' is plain text and notifies nobody. If the body already contains
    '@Display Name' for a user, it is replaced in place so the wording survives;
    otherwise the mention tokens are prepended on their own line.

    Input:
        source: Source name. Empty = default source.
        content: Comment body as written by the caller.
        mention_user_ids: User ids to mention. None/empty = no mention.
    Output:
        MentionedComment with the body and the user ids to notify.
    Raises:
        Error when an id is not a project member; the message lists the members.
    """
    ids = [int(u) for u in (mention_user_ids or []) if u]
    if not ids:
        return _make_mentioned_comment(content, [])

    users = api.read_metadata(source, "users")
    by_id = {u["id"]: u["name"] for u in users}
    unknown = [i for i in ids if i not in by_id]
    if unknown:
        members = [f"{u['name']} (id {u['id']})" for u in users]
        raise Error(NOT_PROJECT_MEMBER, unknown, f"members: {members}")

    body, prepend = content, []
    for i in ids:
        token = f"<@U{i}>"
        if token in body:
            continue
        plain = f"@{by_id[i]}"
        if plain in body:
            body = body.replace(plain, token, 1)
        else:
            prepend.append(token)
    if prepend:
        body = " ".join(prepend) + "\n" + body if body else " ".join(prepend)
    return _make_mentioned_comment(body, ids)


def _make_mentioned_comment(body: str, user_ids: list[int]) -> MentionedComment:
    """Fill a MentionedComment with a body and the users it notifies."""
    mentioned_comment = MentionedComment()
    mentioned_comment.set_body(body)
    mentioned_comment.set_user_ids(user_ids)
    return mentioned_comment


def issue_filter_ids(source: str, status: str, assignee: str, created_by: str,
                      issue_type: str, priority: str, category: str, milestone: str) -> dict:
    """Resolve the shared get_issues / count filter names into id lists.

    Input:
        source: Source name. Empty = default source.
        status: Comma-separated status names of configs/backlog_api_config.json
                (case-insensitive), or 'all'.
        assignee..milestone: Partial names; empty means "no filter".
    Output:
        dict of filter name → list of id strings (or None for "no filter"),
        keyed as status_ids, assignee_ids, created_by_ids, issue_type_ids,
        priority_ids, category_ids, milestone_ids.
    Raises:
        Error for an unknown status name. Ignoring it would drop the filter
        and match every issue.
    """
    known_status_ids = config.BACKLOG_API_CONFIG.get_status_ids()
    status_ids = None
    names = [s.strip().lower() for s in (status or "").split(",") if s.strip()]
    if names and "all" not in names:
        unknown = [n for n in names if n not in known_status_ids]
        if unknown:
            raise Error(UNKNOWN_VALUE, f"status {unknown}", f"valid: {list(known_status_ids)} or 'all'")
        status_ids = [known_status_ids[n] for n in names]
    fields = config.ISSUE_FIELDS
    return {
        "status_ids":     status_ids,
        "assignee_ids":   api.find_user_ids(source, assignee),
        "created_by_ids": api.find_user_ids(source, created_by),
        "issue_type_ids": api.find_option_ids(source, fields[ISSUE_TYPE_FIELD_KEY].get_metadata_kind(), issue_type),
        "priority_ids":   api.find_option_ids(source, fields[PRIORITY_FIELD_KEY].get_metadata_kind(), priority),
        "category_ids":   api.find_option_ids(source, fields[CATEGORY_FIELD_KEY].get_metadata_kind(), category),
        "milestone_ids":  api.find_option_ids(source, fields[MILESTONE_FIELD_KEY].get_metadata_kind(), milestone),
    }
