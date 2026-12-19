"""issue_field.py: one ticket field the tools can set, from configs/issue_fields.json."""

from typing import Optional

from ..config_files import DEFAULT_ISSUE_FIELDS_PATH, read_config_json

FORM_PARAMETER_KEY = "form_parameter"  # the name Backlog takes the field's value under
METADATA_KIND_KEY = "metadata_kind"  # the metadata kind whose names the value is looked up in
HAS_MANY_VALUES_KEY = "has_many_values"  # whether the field takes a list of values
CAN_CLEAR_KEY = "can_clear"  # whether clear_fields may blank the field out


class IssueField:
    """One ticket field: the name Backlog takes it under, and how its value is given."""

    def __init__(self) -> None:
        """Makes an empty field, which read_issue_fields fills with the setters."""
        self._name = ""  # The field's name, as the tools' arguments and clear_fields spell it.
        self._form_parameter = ""  # The name Backlog takes the field's value under, in a form body.
        self._metadata_kind = None  # The metadata kind a name is looked up in; None when the value is sent as given.
        self._has_many_values = False  # Whether the field takes a list of values, sent as a repeated parameter.
        self._can_clear = False  # Whether clear_fields may blank the field out.

    def get_name(self) -> str:
        return self._name

    def set_name(self, name: str) -> None:
        self._name = name

    def get_form_parameter(self) -> str:
        return self._form_parameter

    def set_form_parameter(self, form_parameter: str) -> None:
        self._form_parameter = form_parameter

    def get_metadata_kind(self) -> Optional[str]:
        return self._metadata_kind

    def set_metadata_kind(self, metadata_kind: Optional[str]) -> None:
        self._metadata_kind = metadata_kind

    def get_has_many_values(self) -> bool:
        return self._has_many_values

    def set_has_many_values(self, has_many_values: bool) -> None:
        self._has_many_values = has_many_values

    def get_can_clear(self) -> bool:
        return self._can_clear

    def set_can_clear(self, can_clear: bool) -> None:
        self._can_clear = can_clear


def read_issue_fields(path: str = DEFAULT_ISSUE_FIELDS_PATH) -> dict[str, IssueField]:
    """Returns every ticket field configs/issue_fields.json lists, by name, in the file's order."""
    fields_json = read_config_json(path)
    issue_fields = {}
    for field_name in fields_json:
        field_json = fields_json[field_name]
        issue_field = IssueField()
        issue_field.set_name(field_name)
        issue_field.set_form_parameter(field_json[FORM_PARAMETER_KEY])
        issue_field.set_metadata_kind(field_json[METADATA_KIND_KEY])
        issue_field.set_has_many_values(field_json[HAS_MANY_VALUES_KEY])
        issue_field.set_can_clear(field_json[CAN_CLEAR_KEY])
        issue_fields[field_name] = issue_field
    return issue_fields
