"""server_config.py: the server's own settings, from configs/server_config.json.

Settings that differ from machine to machine (upload folders, the temp folder, the size limits) can be changed in .env;
the values here are their defaults.
"""

from ..config_files import DEFAULT_SERVER_CONFIG_PATH, read_config_json

REQUEST_ATTEMPTS_KEY = "request_attempts"  # how many times a request is sent at most
REQUEST_TIMEOUT_SECONDS_KEY = "request_timeout_seconds"  # how long a request may take
NETWORK_RETRY_WAIT_SECONDS_KEY = "network_retry_wait_seconds"  # the wait before resending after a network error
RATE_LIMIT_FIRST_WAIT_SECONDS_KEY = "rate_limit_first_wait_seconds"  # the first wait after a rate limit
RATE_LIMIT_WAIT_FACTOR_KEY = "rate_limit_wait_factor"  # how much each later wait grows
PARALLEL_WORKERS_KEY = "parallel_workers"  # the threads that act on several issue keys at once
BATCH_WORKERS_KEY = "batch_workers"  # the threads that run a read tool's batch items at once
MAX_BATCH_ITEMS_KEY = "max_batch_items"  # the most batch items one call may run
MAX_ISSUE_KEYS_KEY = "max_issue_keys"  # the most issue keys one call may act on
COMMENT_TEXT_LENGTH_KEY = "comment_text_length"  # how much of a comment a listing keeps
COMMENT_TIME_LENGTH_KEY = "comment_time_length"  # how much of a comment's time a listing keeps
WIKI_TEXT_LENGTH_KEY = "wiki_text_length"  # how much of a wiki page a listing keeps
ACTIVITY_SUMMARY_LENGTH_KEY = "activity_summary_length"  # how much of an activity's summary a listing keeps
DOWNLOAD_CHUNK_BYTES_KEY = "download_chunk_bytes"  # how much of a file is read at once
MAX_REDIRECTS_KEY = "max_redirects"  # the most redirects a URL download follows
USER_AGENT_KEY = "user_agent"  # the User-Agent a URL download sends
TEXT_VIEW_LENGTH_KEY = "text_view_length"  # how much of a text file a view shows
IMAGE_VIEW_MEGABYTES_KEY = "image_view_megabytes"  # the largest image a view shows
FOLDER_LISTING_MAX_FILES_KEY = "folder_listing_max_files"  # the most files a folder listing shows
SAFE_FILENAME_LENGTH_KEY = "safe_filename_length"  # the longest filename the stash creates
STASH_STALE_HOURS_KEY = "stash_stale_hours"  # how long an old run's stash folder is kept
TEMP_FOLDER_NAME_KEY = "temp_folder_name"  # the stash's folder in the system's temp folder
MAX_FILE_MEGABYTES_KEY = "max_file_megabytes"  # the largest file that may be stashed or uploaded
STASH_MAX_MEGABYTES_KEY = "stash_max_megabytes"  # the most the stash may hold
DEFAULT_UPLOAD_FOLDERS_KEY = "default_upload_folders"  # the folders files may be uploaded from


class ServerConfig:
    """The server's own settings: retries, limits, and how much text a listing keeps."""

    def __init__(self) -> None:
        """Makes an empty config, which read_server_config fills with the setters."""
        self._request_attempts = 0  # How many times a request to Backlog is sent at most.
        self._request_timeout_seconds = 0  # How long one request may take before it is given up.
        self._network_retry_wait_seconds = 0  # The wait before a request is resent after a network error.
        self._rate_limit_first_wait_seconds = 0  # The wait before the first resend after Backlog's rate limit.
        self._rate_limit_wait_factor = 0  # What each wait after a rate limit is multiplied by for the next one.
        self._parallel_workers = 0  # The threads that act on several issue keys at once, in one call.
        self._batch_workers = 0  # The threads that run a read tool's batch items at once.
        self._max_batch_items = 0  # The most batch items one call may run.
        self._max_issue_keys = 0  # The most distinct issue keys one call may act on.
        self._comment_text_length = 0  # How many characters of a comment's body a listing keeps.
        self._comment_time_length = 0  # How many characters of a comment's time a listing keeps: the minute.
        self._wiki_text_length = 0  # How many characters of a wiki page's body a listing keeps.
        self._activity_summary_length = 0  # How many characters of an activity's summary a listing keeps.
        self._download_chunk_bytes = 0  # How many bytes of a file are read or written at once.
        self._max_redirects = 0  # The most redirects a URL download follows.
        self._user_agent = ""  # The User-Agent header a URL download sends.
        self._text_view_length = 0  # How many bytes of a text file a view shows.
        self._image_view_megabytes = 0  # The largest image, in megabytes, a view shows as an image.
        self._folder_listing_max_files = 0  # The most files a folder listing shows.
        self._safe_filename_length = 0  # The longest filename the stash creates.
        self._stash_stale_hours = 0  # How long an earlier run's stash folder is kept after its last change.
        self._temp_folder_name = ""  # The stash's folder in the system's temp folder.
        self._max_file_megabytes = 0  # The largest file that may be stashed or uploaded, unless .env says otherwise.
        self._stash_max_megabytes = 0  # The most the stash may hold, unless .env says otherwise.
        self._default_upload_folders = []  # The folders files may be uploaded from, as parts of a path under home.

    def get_request_attempts(self) -> int:
        return self._request_attempts

    def set_request_attempts(self, request_attempts: int) -> None:
        self._request_attempts = request_attempts

    def get_request_timeout_seconds(self) -> float:
        return self._request_timeout_seconds

    def set_request_timeout_seconds(self, request_timeout_seconds: float) -> None:
        self._request_timeout_seconds = request_timeout_seconds

    def get_network_retry_wait_seconds(self) -> float:
        return self._network_retry_wait_seconds

    def set_network_retry_wait_seconds(self, network_retry_wait_seconds: float) -> None:
        self._network_retry_wait_seconds = network_retry_wait_seconds

    def get_rate_limit_first_wait_seconds(self) -> float:
        return self._rate_limit_first_wait_seconds

    def set_rate_limit_first_wait_seconds(self, rate_limit_first_wait_seconds: float) -> None:
        self._rate_limit_first_wait_seconds = rate_limit_first_wait_seconds

    def get_rate_limit_wait_factor(self) -> float:
        return self._rate_limit_wait_factor

    def set_rate_limit_wait_factor(self, rate_limit_wait_factor: float) -> None:
        self._rate_limit_wait_factor = rate_limit_wait_factor

    def get_parallel_workers(self) -> int:
        return self._parallel_workers

    def set_parallel_workers(self, parallel_workers: int) -> None:
        self._parallel_workers = parallel_workers

    def get_batch_workers(self) -> int:
        return self._batch_workers

    def set_batch_workers(self, batch_workers: int) -> None:
        self._batch_workers = batch_workers

    def get_max_batch_items(self) -> int:
        return self._max_batch_items

    def set_max_batch_items(self, max_batch_items: int) -> None:
        self._max_batch_items = max_batch_items

    def get_max_issue_keys(self) -> int:
        return self._max_issue_keys

    def set_max_issue_keys(self, max_issue_keys: int) -> None:
        self._max_issue_keys = max_issue_keys

    def get_comment_text_length(self) -> int:
        return self._comment_text_length

    def set_comment_text_length(self, comment_text_length: int) -> None:
        self._comment_text_length = comment_text_length

    def get_comment_time_length(self) -> int:
        return self._comment_time_length

    def set_comment_time_length(self, comment_time_length: int) -> None:
        self._comment_time_length = comment_time_length

    def get_wiki_text_length(self) -> int:
        return self._wiki_text_length

    def set_wiki_text_length(self, wiki_text_length: int) -> None:
        self._wiki_text_length = wiki_text_length

    def get_activity_summary_length(self) -> int:
        return self._activity_summary_length

    def set_activity_summary_length(self, activity_summary_length: int) -> None:
        self._activity_summary_length = activity_summary_length

    def get_download_chunk_bytes(self) -> int:
        return self._download_chunk_bytes

    def set_download_chunk_bytes(self, download_chunk_bytes: int) -> None:
        self._download_chunk_bytes = download_chunk_bytes

    def get_max_redirects(self) -> int:
        return self._max_redirects

    def set_max_redirects(self, max_redirects: int) -> None:
        self._max_redirects = max_redirects

    def get_user_agent(self) -> str:
        return self._user_agent

    def set_user_agent(self, user_agent: str) -> None:
        self._user_agent = user_agent

    def get_text_view_length(self) -> int:
        return self._text_view_length

    def set_text_view_length(self, text_view_length: int) -> None:
        self._text_view_length = text_view_length

    def get_image_view_megabytes(self) -> float:
        return self._image_view_megabytes

    def set_image_view_megabytes(self, image_view_megabytes: float) -> None:
        self._image_view_megabytes = image_view_megabytes

    def get_folder_listing_max_files(self) -> int:
        return self._folder_listing_max_files

    def set_folder_listing_max_files(self, folder_listing_max_files: int) -> None:
        self._folder_listing_max_files = folder_listing_max_files

    def get_safe_filename_length(self) -> int:
        return self._safe_filename_length

    def set_safe_filename_length(self, safe_filename_length: int) -> None:
        self._safe_filename_length = safe_filename_length

    def get_stash_stale_hours(self) -> float:
        return self._stash_stale_hours

    def set_stash_stale_hours(self, stash_stale_hours: float) -> None:
        self._stash_stale_hours = stash_stale_hours

    def get_temp_folder_name(self) -> str:
        return self._temp_folder_name

    def set_temp_folder_name(self, temp_folder_name: str) -> None:
        self._temp_folder_name = temp_folder_name

    def get_max_file_megabytes(self) -> float:
        return self._max_file_megabytes

    def set_max_file_megabytes(self, max_file_megabytes: float) -> None:
        self._max_file_megabytes = max_file_megabytes

    def get_stash_max_megabytes(self) -> float:
        return self._stash_max_megabytes

    def set_stash_max_megabytes(self, stash_max_megabytes: float) -> None:
        self._stash_max_megabytes = stash_max_megabytes

    def get_default_upload_folders(self) -> list:
        return self._default_upload_folders

    def set_default_upload_folders(self, default_upload_folders: list) -> None:
        self._default_upload_folders = default_upload_folders


def read_server_config(path: str = DEFAULT_SERVER_CONFIG_PATH) -> ServerConfig:
    """Returns the server's settings that configs/server_config.json holds."""
    config_json = read_config_json(path)
    server_config = ServerConfig()
    server_config.set_request_attempts(config_json[REQUEST_ATTEMPTS_KEY])
    server_config.set_request_timeout_seconds(config_json[REQUEST_TIMEOUT_SECONDS_KEY])
    server_config.set_network_retry_wait_seconds(config_json[NETWORK_RETRY_WAIT_SECONDS_KEY])
    server_config.set_rate_limit_first_wait_seconds(config_json[RATE_LIMIT_FIRST_WAIT_SECONDS_KEY])
    server_config.set_rate_limit_wait_factor(config_json[RATE_LIMIT_WAIT_FACTOR_KEY])
    server_config.set_parallel_workers(config_json[PARALLEL_WORKERS_KEY])
    server_config.set_batch_workers(config_json[BATCH_WORKERS_KEY])
    server_config.set_max_batch_items(config_json[MAX_BATCH_ITEMS_KEY])
    server_config.set_max_issue_keys(config_json[MAX_ISSUE_KEYS_KEY])
    server_config.set_comment_text_length(config_json[COMMENT_TEXT_LENGTH_KEY])
    server_config.set_comment_time_length(config_json[COMMENT_TIME_LENGTH_KEY])
    server_config.set_wiki_text_length(config_json[WIKI_TEXT_LENGTH_KEY])
    server_config.set_activity_summary_length(config_json[ACTIVITY_SUMMARY_LENGTH_KEY])
    server_config.set_download_chunk_bytes(config_json[DOWNLOAD_CHUNK_BYTES_KEY])
    server_config.set_max_redirects(config_json[MAX_REDIRECTS_KEY])
    server_config.set_user_agent(config_json[USER_AGENT_KEY])
    server_config.set_text_view_length(config_json[TEXT_VIEW_LENGTH_KEY])
    server_config.set_image_view_megabytes(config_json[IMAGE_VIEW_MEGABYTES_KEY])
    server_config.set_folder_listing_max_files(config_json[FOLDER_LISTING_MAX_FILES_KEY])
    server_config.set_safe_filename_length(config_json[SAFE_FILENAME_LENGTH_KEY])
    server_config.set_stash_stale_hours(config_json[STASH_STALE_HOURS_KEY])
    server_config.set_temp_folder_name(config_json[TEMP_FOLDER_NAME_KEY])
    server_config.set_max_file_megabytes(config_json[MAX_FILE_MEGABYTES_KEY])
    server_config.set_stash_max_megabytes(config_json[STASH_MAX_MEGABYTES_KEY])
    server_config.set_default_upload_folders(config_json[DEFAULT_UPLOAD_FOLDERS_KEY])
    return server_config
