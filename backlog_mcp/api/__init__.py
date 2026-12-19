"""__init__.py: the HTTP layer to Backlog, everything below the MCP tools.

Its modules, each for one concern: secrets takes API keys out of errors; sources finds the space a source name stands
for; endpoints names Backlog's endpoints; http sends every request; metadata reads and caches the project's metadata
and finds ids by name; json_trimming cuts Backlog's answers down; issue_pages reads issues and comments a page at a
time; parallel runs a job for several keys at once. Their functions are imported here, so the tools reach them as `api.<name>`.
"""

from .secrets import scrub_error, scrub_secrets
from .sources import USE_DEFAULT_SOURCE, find_source, list_source_names, read_project_key, resolve_source_name
from .http import delete, get, make_flag_text, make_url, open_download, patch, post, upload_file
from .metadata import (
    clear_metadata_cache, find_field_id, find_field_ids, find_option_ids, find_user_ids, read_cached_metadata,
    read_metadata, read_project_id,
)
from .json_trimming import (
    list_comment_attachments, slim_activity, slim_comment, slim_each, slim_issue, slim_notification, slim_wiki,
)
from .issue_pages import count_issues, fetch_all_comments, fetch_issues, fetch_recent_comments
from .parallel import run_in_parallel, split_results

__all__ = [
    "scrub_error", "scrub_secrets",
    "USE_DEFAULT_SOURCE", "find_source", "list_source_names", "read_project_key", "resolve_source_name",
    "delete", "get", "make_flag_text", "make_url", "open_download", "patch", "post", "upload_file",
    "clear_metadata_cache", "find_field_id", "find_field_ids", "find_option_ids", "find_user_ids",
    "read_cached_metadata", "read_metadata", "read_project_id",
    "list_comment_attachments", "slim_activity", "slim_comment", "slim_each", "slim_issue", "slim_notification",
    "slim_wiki",
    "count_issues", "fetch_all_comments", "fetch_issues", "fetch_recent_comments",
    "run_in_parallel", "split_results",
]
