"""project_settings.py: the tool that manages the project's lists: categories, issue types, milestones, custom fields.

The four share one tool because they share one shape: add, update or delete a named item. Each list's endpoint is the
endpoint of its metadata kind, from configs/backlog_api_config.json.
"""

from typing import Literal

from .. import api, config
from ..api import USE_DEFAULT_SOURCE
from ..app import mcp
from ..batch import batch_in_order
from ..json_names import (
    ADD_TEXT, ARCHIVED_KEY, CATEGORIES_KIND_KEY, CATEGORY_TEXT, COLOR_KEY, CUSTOM_FIELD_TEXT, CUSTOM_FIELDS_KIND_KEY,
    DELETE_TEXT, DESCRIPTION_KEY, ISSUE_TYPE_TEXT, ISSUE_TYPES_KIND_KEY, MILESTONE_TEXT, MILESTONES_KIND_KEY,
    NAME_KEY, RELEASE_DUE_DATE_KEY, REQUIRED_KEY, START_DATE_KEY, SUBSTITUTE_ISSUE_TYPE_ID_KEY, TRUE_TEXT, TYPE_ID_KEY,
    UPDATE_TEXT,
)
from ..structures.error import NOTHING_TO_UPDATE, REQUIRED, Error

# The metadata kind whose endpoint each kind of setting is managed at.
SETTING_METADATA_KINDS = {
    CATEGORY_TEXT: CATEGORIES_KIND_KEY,
    ISSUE_TYPE_TEXT: ISSUE_TYPES_KIND_KEY,
    MILESTONE_TEXT: MILESTONES_KIND_KEY,
    CUSTOM_FIELD_TEXT: CUSTOM_FIELDS_KIND_KEY,
}
# The endpoint of one item of a list.
SETTING_ITEM_ENDPOINT = "{settings_endpoint}/{item_id}"
# The arguments an error names when they are missing.
ITEM_ID_ARGUMENT = "item_id"
NAME_ARGUMENT = "name"
FIELD_TYPE_ID_ARGUMENT = "field_type_id"
SUBSTITUTE_ISSUE_TYPE_ID_ARGUMENT = "substitute_issue_type_id"


@mcp.tool()
@batch_in_order
def manage_project_setting(kind: Literal[CATEGORY_TEXT, ISSUE_TYPE_TEXT, MILESTONE_TEXT, CUSTOM_FIELD_TEXT], action: Literal[ADD_TEXT, UPDATE_TEXT, DELETE_TEXT], source: str = USE_DEFAULT_SOURCE, item_id: int = 0, name: str = "", description: str = "", color: str = "", start_date: str = "", release_due_date: str = "", archived: bool = False, field_type_id: int = 0, required: bool = False, substitute_issue_type_id: int = 0) -> dict:
    """Create, rename or delete the project's configurable lists — categories,
    issue types, milestones/versions and custom fields.
    Read the current values with get_project_metadata first.
    ⚠️ Deletes are IRREVERSIBLE — confirm with user before calling.

    Args:
        kind: What to manage — 'category' (カテゴリー), 'issue_type' (種別),
              'milestone' (マイルストーン / 発生バージョン), or 'custom_field'.
        action: 'add', 'update' or 'delete'.
        source: Source name from get_sources. Empty = default source.
        item_id: Id of the item to update or delete (from get_project_metadata).
                 Ignored for action='add'.
        name: Name for add/update. Empty on update = keep current.
        description: Milestone or custom-field description.
        color: Issue-type colour hex. Allowed: #e30000 #990000 #934981 #814fbc
               #2779c4 #007e9a #7ea800 #ff9200 #ff3265 #666665. Default #e30000
               when adding an issue type.
        start_date: Milestone start date (YYYY-MM-DD).
        release_due_date: Milestone release due date (YYYY-MM-DD).
        archived: kind='milestone', action='update' — True archives the milestone.
        field_type_id: Custom field type when adding — 1=Text 2=TextArea 3=Numeric
                       4=Date 5=SingleList 6=MultipleList 7=CheckBox 8=Radio.
        required: Custom field — True makes it mandatory on issue creation.
        substitute_issue_type_id: Required when deleting an issue type — existing
                                  issues are migrated to this type.

    Returns:
        dict: the created / updated / deleted object as returned by Backlog,
        or {'error': message} for a missing argument.
        The metadata cache is cleared on success so later name lookups see the change.
    """
    settings_endpoint = _make_settings_endpoint(source, kind)
    if action == DELETE_TEXT:
        setting_json = _delete_setting(source, settings_endpoint, kind, item_id, substitute_issue_type_id)
    else:
        form = _make_setting_form(kind, name, description, color, start_date, release_due_date, required)
        if action == ADD_TEXT:
            setting_json = _add_setting(source, settings_endpoint, kind, form, field_type_id)
        else:
            setting_json = _update_setting(source, settings_endpoint, kind, form, item_id, archived)
    # Later name lookups must see the change.
    api.clear_metadata_cache()
    return setting_json


def _make_settings_endpoint(source: str, kind: str) -> str:
    """Returns the endpoint of a kind of setting's list, in the source's project."""
    metadata_kind = SETTING_METADATA_KINDS[kind]
    metadata_endpoints = config.BACKLOG_API_CONFIG.get_metadata_endpoints()
    endpoint_pattern = metadata_endpoints[metadata_kind]
    project_key = api.read_project_key(source)
    return endpoint_pattern.format(project_key=project_key)


def _delete_setting(source: str, settings_endpoint: str, kind: str, item_id: int, substitute_issue_type_id: int) -> dict:
    """Deletes one item of a list, and returns it; an issue type's issues move to the substitute type."""
    if not item_id:
        raise Error(REQUIRED, ITEM_ID_ARGUMENT, "for action='delete'")
    parameters = None
    if kind == ISSUE_TYPE_TEXT:
        if not substitute_issue_type_id:
            raise Error(REQUIRED, SUBSTITUTE_ISSUE_TYPE_ID_ARGUMENT, "to delete an issue type")
        parameters = {SUBSTITUTE_ISSUE_TYPE_ID_KEY: substitute_issue_type_id}
    item_endpoint = SETTING_ITEM_ENDPOINT.format(settings_endpoint=settings_endpoint, item_id=item_id)
    return api.delete(source, item_endpoint, parameters)


def _make_setting_form(kind: str, name: str, description: str, color: str, start_date: str, release_due_date: str, required: bool) -> dict:
    """Returns the form of the fields given that the kind of setting takes, for both adding and updating."""
    form = {}
    if name:
        form[NAME_KEY] = name
    if description:
        form[DESCRIPTION_KEY] = description
    if kind == ISSUE_TYPE_TEXT and color:
        form[COLOR_KEY] = color
    if kind == MILESTONE_TEXT:
        if start_date:
            form[START_DATE_KEY] = start_date
        if release_due_date:
            form[RELEASE_DUE_DATE_KEY] = release_due_date
    if kind == CUSTOM_FIELD_TEXT and required:
        form[REQUIRED_KEY] = TRUE_TEXT
    return form


def _add_setting(source: str, settings_endpoint: str, kind: str, form: dict, field_type_id: int) -> dict:
    """Adds an item to a list, and returns it; an issue type gets the default colour when it has none."""
    if kind == CUSTOM_FIELD_TEXT:
        if not field_type_id:
            raise Error(REQUIRED, FIELD_TYPE_ID_ARGUMENT, "to add a custom field")
        form[TYPE_ID_KEY] = field_type_id
    if NAME_KEY not in form:
        raise Error(REQUIRED, NAME_ARGUMENT, "for action='add'")
    if kind == ISSUE_TYPE_TEXT and COLOR_KEY not in form:
        form[COLOR_KEY] = config.BACKLOG_API_CONFIG.get_default_issue_type_color()
    return api.post(source, settings_endpoint, form)


def _update_setting(source: str, settings_endpoint: str, kind: str, form: dict, item_id: int, archived: bool) -> dict:
    """Changes one item of a list, and returns it; a milestone can be archived too."""
    if kind == MILESTONE_TEXT and archived:
        form[ARCHIVED_KEY] = TRUE_TEXT
    if not item_id:
        raise Error(REQUIRED, ITEM_ID_ARGUMENT, "for action='update'")
    if not form:
        raise Error(NOTHING_TO_UPDATE, "pass at least one field")
    item_endpoint = SETTING_ITEM_ENDPOINT.format(settings_endpoint=settings_endpoint, item_id=item_id)
    return api.patch(source, item_endpoint, form)
