"""json_names.py: every key the server reads from or writes into JSON, forms and query strings.

Backlog's own keys are spelled as Backlog spells them. The keys of the tools' answers are part of the server's public
interface: Claude and the README rely on them, so they change only when a tool's answer is meant to change.
"""

#===------------------------------------------------------------------------===#
# Keys of the stashed files the tools answer with
#===------------------------------------------------------------------------===#

# A stashed file's handle.
HANDLE_KEY = "handle"
# A file's name, or the name of a Backlog object.
NAME_KEY = "name"
# A file's size in bytes.
SIZE_KEY = "size"
# A file's MIME type.
MIME_KEY = "mime"
# A file's path on disk.
PATH_KEY = "path"
# Where a stashed file came from.
ORIGIN_KEY = "origin"

#===------------------------------------------------------------------------===#
# Backlog's issue search parameters
#===------------------------------------------------------------------------===#

# Text to find in an issue's title and description.
KEYWORD_KEY = "keyword"
# The earliest update date.
UPDATED_SINCE_KEY = "updatedSince"
# The latest update date.
UPDATED_UNTIL_KEY = "updatedUntil"
# The earliest creation date.
CREATED_SINCE_KEY = "createdSince"
# The latest creation date.
CREATED_UNTIL_KEY = "createdUntil"
# The earliest due date.
DUE_DATE_SINCE_KEY = "dueDateSince"
# The latest due date.
DUE_DATE_UNTIL_KEY = "dueDateUntil"
# The projects to search in.
PROJECT_IDS_KEY = "projectId[]"
# The assignees to match.
ASSIGNEE_IDS_KEY = "assigneeId[]"
# The creators to match.
CREATED_USER_IDS_KEY = "createdUserId[]"
# The statuses to match.
STATUS_IDS_KEY = "statusId[]"
# The issue types to match.
ISSUE_TYPE_IDS_KEY = "issueTypeId[]"
# The priorities to match.
PRIORITY_IDS_KEY = "priorityId[]"
# The categories to match.
CATEGORY_IDS_KEY = "categoryId[]"
# The milestones to match.
MILESTONE_IDS_KEY = "milestoneId[]"
# The parent issues whose children to match.
PARENT_ISSUE_IDS_KEY = "parentIssueId[]"
