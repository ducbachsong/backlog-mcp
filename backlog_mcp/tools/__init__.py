"""__init__.py: every MCP tool, one module for each subject.

Importing this package registers the tools: each module puts its functions on the server with `@mcp.tool()` when it is
imported, so the imports below are the registration.

    metadata          get_sources, get_project_metadata
    issues            get_issues, get_issue, get_related_issues, create_issue, update_issues, delete_issue
    comments          get_comments, add_comment, manage_comment
    attachments       get_attachments
    files             manage_files
    project_settings  manage_project_setting
    wiki              get_wikis, manage_wiki_page
    activity          get_activities, get_recently_viewed, get_notifications, mark_notifications_read
    social            manage_watchers, add_star
"""

from . import (  # noqa: F401  (imported to register their tools)
    metadata,
    issues,
    comments,
    attachments,
    files,
    project_settings,
    wiki,
    activity,
    social,
)
