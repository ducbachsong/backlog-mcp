"""backlog_api_config.py: the facts about Backlog's API that the server needs, from configs/backlog_api_config.json."""

from ..config_files import DEFAULT_BACKLOG_API_CONFIG_PATH, read_config_json

URL_SCHEME_KEY = "url_scheme"  # the scheme of every request URL
API_FOLDER_KEY = "api_folder"  # the folder the API sits under on a space's host
API_VERSION_KEY = "api_version"  # the API version the server speaks
PAGE_SIZE_KEY = "page_size"  # the most rows a list endpoint returns at once
STATUS_IDS_KEY = "status_ids"  # the built-in statuses' ids by name
NORMAL_PRIORITY_ID_KEY = "normal_priority_id"  # the id of the Normal priority
DEFAULT_ISSUE_TYPE_COLOR_KEY = "default_issue_type_color"  # the colour a new issue type gets
METADATA_ENDPOINTS_KEY = "metadata_endpoints"  # each metadata kind's endpoint


class BacklogApiConfig:
    """The facts about Backlog's API that hold in every space."""

    def __init__(self) -> None:
        """Makes an empty config, which read_backlog_api_config fills with the setters."""
        self._url_scheme = ""  # The scheme of every request URL.
        self._api_folder = ""  # The folder the API sits under on a space's host.
        self._api_version = ""  # The API version the server speaks.
        self._page_size = 0  # The most rows a list endpoint returns at once.
        self._status_ids = {}  # The ids of the statuses every project has, by the names get_issues takes.
        self._normal_priority_id = 0  # The id of the Normal priority, the same in every space.
        self._default_issue_type_color = ""  # The colour an issue type gets when none is given.
        self._metadata_endpoints = {}  # Each metadata kind's endpoint, with {project_key} in place of the key.

    def get_url_scheme(self) -> str:
        return self._url_scheme

    def set_url_scheme(self, url_scheme: str) -> None:
        self._url_scheme = url_scheme

    def get_api_folder(self) -> str:
        return self._api_folder

    def set_api_folder(self, api_folder: str) -> None:
        self._api_folder = api_folder

    def get_api_version(self) -> str:
        return self._api_version

    def set_api_version(self, api_version: str) -> None:
        self._api_version = api_version

    def get_page_size(self) -> int:
        return self._page_size

    def set_page_size(self, page_size: int) -> None:
        self._page_size = page_size

    def get_status_ids(self) -> dict:
        return self._status_ids

    def set_status_ids(self, status_ids: dict) -> None:
        self._status_ids = status_ids

    def get_normal_priority_id(self) -> int:
        return self._normal_priority_id

    def set_normal_priority_id(self, normal_priority_id: int) -> None:
        self._normal_priority_id = normal_priority_id

    def get_default_issue_type_color(self) -> str:
        return self._default_issue_type_color

    def set_default_issue_type_color(self, default_issue_type_color: str) -> None:
        self._default_issue_type_color = default_issue_type_color

    def get_metadata_endpoints(self) -> dict:
        return self._metadata_endpoints

    def set_metadata_endpoints(self, metadata_endpoints: dict) -> None:
        self._metadata_endpoints = metadata_endpoints

    def limit_count(self, count: int) -> int:
        """Returns the count, raised to 1 and lowered to the page size, as a list endpoint takes it."""
        at_least_one = max(1, count)
        return min(at_least_one, self._page_size)

    def make_base_url(self, host: str) -> str:
        """Returns the URL every endpoint path of a space on this host is added to."""
        return f"{self._url_scheme}://{host}/{self._api_folder}/{self._api_version}"


def read_backlog_api_config(path: str = DEFAULT_BACKLOG_API_CONFIG_PATH) -> BacklogApiConfig:
    """Returns the facts about Backlog's API that configs/backlog_api_config.json holds."""
    config_json = read_config_json(path)
    backlog_api_config = BacklogApiConfig()
    backlog_api_config.set_url_scheme(config_json[URL_SCHEME_KEY])
    backlog_api_config.set_api_folder(config_json[API_FOLDER_KEY])
    backlog_api_config.set_api_version(config_json[API_VERSION_KEY])
    backlog_api_config.set_page_size(config_json[PAGE_SIZE_KEY])
    backlog_api_config.set_status_ids(config_json[STATUS_IDS_KEY])
    backlog_api_config.set_normal_priority_id(config_json[NORMAL_PRIORITY_ID_KEY])
    backlog_api_config.set_default_issue_type_color(config_json[DEFAULT_ISSUE_TYPE_COLOR_KEY])
    backlog_api_config.set_metadata_endpoints(config_json[METADATA_ENDPOINTS_KEY])
    return backlog_api_config
