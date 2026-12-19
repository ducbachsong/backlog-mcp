"""issue_filter.py: the filters of an issue search, which the listing and the count share."""

from typing import Optional

from ..json_names import (
    ASSIGNEE_IDS_KEY, CATEGORY_IDS_KEY, CREATED_SINCE_KEY, CREATED_UNTIL_KEY, CREATED_USER_IDS_KEY, DUE_DATE_SINCE_KEY,
    DUE_DATE_UNTIL_KEY, ISSUE_TYPE_IDS_KEY, KEYWORD_KEY, MILESTONE_IDS_KEY, PARENT_ISSUE_IDS_KEY, PRIORITY_IDS_KEY,
    PROJECT_IDS_KEY, STATUS_IDS_KEY, UPDATED_SINCE_KEY, UPDATED_UNTIL_KEY,
)


class IssueFilter:
    """The filters of an issue search. An empty text or a None list filters nothing."""

    def __init__(self) -> None:
        """Makes a filter that matches every issue, which the caller narrows with the setters."""
        self._keyword = ""  # Text to find in the title and the description.
        self._updated_since = ""  # The earliest update date, YYYY-MM-DD, included.
        self._updated_until = ""  # The latest update date, YYYY-MM-DD, included.
        self._created_since = ""  # The earliest creation date, YYYY-MM-DD, included.
        self._created_until = ""  # The latest creation date, YYYY-MM-DD, included.
        self._due_date_since = ""  # The earliest due date, YYYY-MM-DD, included.
        self._due_date_until = ""  # The latest due date, YYYY-MM-DD, included.
        self._assignee_ids = None  # The assignees' user ids; an issue matches any of them.
        self._created_user_ids = None  # The creators' user ids.
        self._status_ids = None  # The status ids.
        self._issue_type_ids = None  # The issue type ids.
        self._priority_ids = None  # The priority ids.
        self._category_ids = None  # The category ids.
        self._milestone_ids = None  # The milestone ids.
        self._parent_issue_ids = None  # The ids of the parent issues whose children match.

    def get_keyword(self) -> str:
        return self._keyword

    def set_keyword(self, keyword: str) -> None:
        self._keyword = keyword

    def get_updated_since(self) -> str:
        return self._updated_since

    def set_updated_since(self, updated_since: str) -> None:
        self._updated_since = updated_since

    def get_updated_until(self) -> str:
        return self._updated_until

    def set_updated_until(self, updated_until: str) -> None:
        self._updated_until = updated_until

    def get_created_since(self) -> str:
        return self._created_since

    def set_created_since(self, created_since: str) -> None:
        self._created_since = created_since

    def get_created_until(self) -> str:
        return self._created_until

    def set_created_until(self, created_until: str) -> None:
        self._created_until = created_until

    def get_due_date_since(self) -> str:
        return self._due_date_since

    def set_due_date_since(self, due_date_since: str) -> None:
        self._due_date_since = due_date_since

    def get_due_date_until(self) -> str:
        return self._due_date_until

    def set_due_date_until(self, due_date_until: str) -> None:
        self._due_date_until = due_date_until

    def get_assignee_ids(self) -> Optional[list]:
        return self._assignee_ids

    def set_assignee_ids(self, assignee_ids: Optional[list]) -> None:
        self._assignee_ids = assignee_ids

    def get_created_user_ids(self) -> Optional[list]:
        return self._created_user_ids

    def set_created_user_ids(self, created_user_ids: Optional[list]) -> None:
        self._created_user_ids = created_user_ids

    def get_status_ids(self) -> Optional[list]:
        return self._status_ids

    def set_status_ids(self, status_ids: Optional[list]) -> None:
        self._status_ids = status_ids

    def get_issue_type_ids(self) -> Optional[list]:
        return self._issue_type_ids

    def set_issue_type_ids(self, issue_type_ids: Optional[list]) -> None:
        self._issue_type_ids = issue_type_ids

    def get_priority_ids(self) -> Optional[list]:
        return self._priority_ids

    def set_priority_ids(self, priority_ids: Optional[list]) -> None:
        self._priority_ids = priority_ids

    def get_category_ids(self) -> Optional[list]:
        return self._category_ids

    def set_category_ids(self, category_ids: Optional[list]) -> None:
        self._category_ids = category_ids

    def get_milestone_ids(self) -> Optional[list]:
        return self._milestone_ids

    def set_milestone_ids(self, milestone_ids: Optional[list]) -> None:
        self._milestone_ids = milestone_ids

    def get_parent_issue_ids(self) -> Optional[list]:
        return self._parent_issue_ids

    def set_parent_issue_ids(self, parent_issue_ids: Optional[list]) -> None:
        self._parent_issue_ids = parent_issue_ids

    def make_query_parameters(self) -> dict:
        """Returns the single-value query parameters of the filters that are set."""
        parameters = {
            KEYWORD_KEY: self._keyword,
            UPDATED_SINCE_KEY: self._updated_since,
            UPDATED_UNTIL_KEY: self._updated_until,
            CREATED_SINCE_KEY: self._created_since,
            CREATED_UNTIL_KEY: self._created_until,
            DUE_DATE_SINCE_KEY: self._due_date_since,
            DUE_DATE_UNTIL_KEY: self._due_date_until,
        }
        set_parameters = {}
        for parameter_name in parameters:
            parameter_value = parameters[parameter_name]
            # An empty text means "no filter", so it is left out rather than sent empty.
            if parameter_value:
                set_parameters[parameter_name] = parameter_value
        return set_parameters

    def make_list_parameters(self, project_id: int) -> dict:
        """Returns the repeated query parameters: the project, then each id-list filter that is set."""
        parameters = {
            ASSIGNEE_IDS_KEY: self._assignee_ids,
            CREATED_USER_IDS_KEY: self._created_user_ids,
            STATUS_IDS_KEY: self._status_ids,
            ISSUE_TYPE_IDS_KEY: self._issue_type_ids,
            PRIORITY_IDS_KEY: self._priority_ids,
            CATEGORY_IDS_KEY: self._category_ids,
            MILESTONE_IDS_KEY: self._milestone_ids,
            PARENT_ISSUE_IDS_KEY: self._parent_issue_ids,
        }
        set_parameters = {PROJECT_IDS_KEY: [project_id]}
        for parameter_name in parameters:
            parameter_ids = parameters[parameter_name]
            if parameter_ids:
                set_parameters[parameter_name] = parameter_ids
        return set_parameters
