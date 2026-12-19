"""endpoints.py: every Backlog endpoint the server calls, below the API's base URL.

A word in braces stands for a value the caller fills in with str.format. The endpoints of the metadata kinds live in
configs/backlog_api_config.json instead, beside the kinds they list.
"""

#===------------------------------------------------------------------------===#
# Issues and comments
#===------------------------------------------------------------------------===#

ISSUES_ENDPOINT = "/issues"  # lists and creates issues
ISSUES_COUNT_ENDPOINT = "/issues/count"  # counts issues
ISSUE_ENDPOINT = "/issues/{issue_key}"  # reads, changes and deletes one issue
CHILD_ISSUES_ENDPOINT = "/issues/{issue_key}/childIssues"  # lists an issue's sub-tasks
ISSUE_COMMENTS_ENDPOINT = "/issues/{issue_key}/comments"  # lists and posts an issue's comments
ISSUE_COMMENT_ENDPOINT = "/issues/{issue_key}/comments/{comment_id}"  # reads, changes and deletes one comment
ISSUE_WATCHERS_ENDPOINT = "/issues/{issue_key}/watchers"  # lists and adds an issue's watchers
ISSUE_WATCHER_ENDPOINT = "/issues/{issue_key}/watchers/{user_id}"  # removes one watcher

#===------------------------------------------------------------------------===#
# Attachments
#===------------------------------------------------------------------------===#

# The files attached to an issue, by kind of target: {target} is the issue key or the wiki page id.
ISSUE_ATTACHMENTS_ENDPOINT = "/issues/{target}/attachments"  # lists an issue's files
ISSUE_ATTACHMENT_ENDPOINT = "/issues/{target}/attachments/{attachment_id}"  # downloads one of an issue's files
WIKI_ATTACHMENTS_ENDPOINT = "/wikis/{target}/attachments"  # lists a wiki page's files, and attaches staged files
WIKI_ATTACHMENT_ENDPOINT = "/wikis/{target}/attachments/{attachment_id}"  # downloads one of a wiki page's files
SPACE_ATTACHMENT_ENDPOINT = "/space/attachment"  # stages a file for a later write to attach

#===------------------------------------------------------------------------===#
# Wiki pages
#===------------------------------------------------------------------------===#

WIKIS_ENDPOINT = "/wikis"  # lists and creates wiki pages
WIKIS_COUNT_ENDPOINT = "/wikis/count"  # counts wiki pages
WIKI_ENDPOINT = "/wikis/{wiki_id}"  # reads, changes and deletes one wiki page

#===------------------------------------------------------------------------===#
# Activity, notifications, stars and the space
#===------------------------------------------------------------------------===#

SPACE_ACTIVITIES_ENDPOINT = "/space/activities"  # the activity of every project in the space
PROJECT_ACTIVITIES_ENDPOINT = "/projects/{project_key}/activities"  # the activity of one project
RECENTLY_VIEWED_ISSUES_ENDPOINT = "/users/myself/recentlyViewedIssues"  # the issues the API user viewed last
RECENTLY_VIEWED_WIKIS_ENDPOINT = "/users/myself/recentlyViewedWikis"  # the wiki pages the API user viewed last
NOTIFICATIONS_ENDPOINT = "/notifications"  # lists the API user's notifications
NOTIFICATIONS_COUNT_ENDPOINT = "/notifications/count"  # counts the API user's notifications
NOTIFICATION_READ_ENDPOINT = "/notifications/{notification_id}/markAsRead"  # marks one notification read
NOTIFICATIONS_READ_ENDPOINT = "/notifications/markAsRead"  # marks every notification read
STARS_ENDPOINT = "/stars"  # stars an issue, a comment or a wiki page
PROJECTS_ENDPOINT = "/projects"  # every project the API key can see
MYSELF_ENDPOINT = "/users/myself"  # the API user's own profile
