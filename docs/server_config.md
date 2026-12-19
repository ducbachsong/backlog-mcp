# configs/server_config.json

The server's own settings: choices made here, not facts about Backlog. The server reads the file once at startup,
into `ServerConfig`. The last four can be changed for one machine in `.env`; the values here are their defaults.

| Entry | What it means | When it is used |
|---|---|---|
| `request_attempts` | How many times a request to Backlog is sent at most. | Every request: after a rate limit (HTTP 429), and after a network error that cannot have reached Backlog, or any network error for a GET. |
| `request_timeout_seconds` | How long one request may take before it is given up. | Every request to Backlog, and every URL download. |
| `network_retry_wait_seconds` | The wait before a request is sent again after a network error. | Resending after a timeout or a dropped connection. |
| `rate_limit_first_wait_seconds` | The wait before the first resend after Backlog's rate limit. | Resending after HTTP 429. |
| `rate_limit_wait_factor` | What each wait after a rate limit is multiplied by for the next one. | Resending after HTTP 429 again. |
| `parallel_workers` | The threads that act on several issue keys at once, in one call. | `get_issue`, `get_comments`, `update_issues`, `delete_issue`, `get_attachments(save=True)`. |
| `batch_workers` | The threads that run a read tool's batch items at once. Tools that act on several keys multiply this, so it is kept low. | Batch mode of a read tool. |
| `max_batch_items` | The most items one batch call may run. | Batch mode. |
| `max_issue_keys` | The most distinct issue keys one call may act on. A longer list is refused, never cut short. | Every tool that takes `issue_keys`. |
| `comment_text_length` | How many characters of a comment's body a listing keeps. | `get_comments(last_n=N)`. |
| `comment_time_length` | How many characters of a comment's time a listing keeps: up to the minute. | `get_comments(last_n=N)`. |
| `wiki_text_length` | How many characters of a wiki page's body a listing keeps. | `get_wikis` and `get_recently_viewed(kind='wikis')`. |
| `activity_summary_length` | How many characters of an activity's summary a listing keeps. | `get_activities`. |
| `download_chunk_bytes` | How many bytes of a file are read or written at once. | Downloading attachments and URLs, and copying local files into the stash. |
| `max_redirects` | The most redirects a URL download follows. | `manage_files(action='add', url=...)`. |
| `user_agent` | The User-Agent header a URL download sends. | `manage_files(action='add', url=...)`. |
| `text_view_length` | How many bytes of a stashed text file a view shows. | `manage_files(action='view')`. |
| `image_view_megabytes` | The largest stashed image a view shows as an image. | `manage_files(action='view')`. |
| `folder_listing_max_files` | The most files a folder listing shows. | `manage_files(action='list_dir')`. |
| `safe_filename_length` | The longest filename the stash creates on disk. | Stashing any file. |
| `stash_stale_hours` | How long a stash folder left by an earlier run is kept after its last change. Other servers may be running beside this one, so a folder is removed only when it has been idle this long. | Server start. |
| `temp_folder_name` | The stash's folder in the system's temp folder. `BACKLOG_MCP_TEMP_DIR` in `.env` replaces the whole path. | Server start. |
| `max_file_megabytes` | The largest file that may be stashed or uploaded. `BACKLOG_MCP_MAX_FILE_MB` in `.env` replaces it. | Stashing or uploading any file. |
| `stash_max_megabytes` | The most the stash may hold. `BACKLOG_MCP_STASH_MAX_MB` in `.env` replaces it. | Stashing any file. |
| `default_upload_folders` | The folders local files may be uploaded from, each as the parts of a path under the user's home folder. Folders that do not exist are left out. `BACKLOG_MCP_UPLOAD_DIRS` in `.env` replaces the list. | Server start. |
