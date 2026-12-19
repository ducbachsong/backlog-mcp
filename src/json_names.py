"""json_names.py: every key and fixed value the server reads from or writes into JSON, forms and query strings.

Backlog's keys are spelled as Backlog spells them. The keys of the tools' answers are part of the server's public
interface: Claude and the README rely on them, so they change only when a tool's answer is meant to change. A spelling
that is both a Backlog key and an answer key has one constant.
"""

#===------------------------------------------------------------------------===#
# Keys of Backlog's objects
#===------------------------------------------------------------------------===#

ID_KEY = "id"  # an object's id
NAME_KEY = "name"  # an object's or a file's name
ISSUE_KEY_KEY = "issueKey"  # an issue's key
SUMMARY_KEY = "summary"  # an issue's title, or an activity's summary
STATUS_KEY = "status"  # an issue's status
ISSUE_TYPE_KEY = "issueType"  # an issue's type
PRIORITY_KEY = "priority"  # an issue's priority
RESOLUTION_KEY = "resolution"  # an issue's resolution
ASSIGNEE_KEY = "assignee"  # an issue's assignee
CREATED_USER_KEY = "createdUser"  # who created an object
CATEGORY_KEY = "category"  # an issue's categories
MILESTONE_KEY = "milestone"  # an issue's milestones
VERSIONS_KEY = "versions"  # an issue's versions, as Backlog names the list
VERSION_KEY = "version"  # an issue's versions, as a listing names them
PARENT_ISSUE_ID_KEY = "parentIssueId"  # the id of an issue's parent
CREATED_KEY = "created"  # when an object was created
UPDATED_KEY = "updated"  # when an object was last changed; in update_issues' answer, how many issues changed
START_DATE_KEY = "startDate"  # an issue's or a milestone's start date
DUE_DATE_KEY = "dueDate"  # an issue's due date
ESTIMATED_HOURS_KEY = "estimatedHours"  # an issue's estimated hours
ACTUAL_HOURS_KEY = "actualHours"  # an issue's actual hours
CONTENT_KEY = "content"  # a comment's or a wiki page's body; an activity's details
CHANGE_LOG_KEY = "changeLog"  # what a comment changed
ATTACHMENT_INFO_KEY = "attachmentInfo"  # the file a change-log entry attached
FIELD_KEY = "field"  # the field a change-log entry changed
NEW_VALUE_KEY = "newValue"  # a change-log entry's new value
TAGS_KEY = "tags"  # a wiki page's tags
TYPE_KEY = "type"  # an activity's type
KEY_ID_KEY = "key_id"  # the number in an activity's issue key
PROJECT_KEY = "project"  # the project an activity happened in
PROJECT_KEY_KEY = "projectKey"  # a project's key
ALREADY_READ_KEY = "alreadyRead"  # whether a notification was read
REASON_KEY = "reason"  # why a notification was sent
ISSUE_KEY = "issue"  # the issue of a notification or of a recently viewed item
SENDER_KEY = "sender"  # who caused a notification
PAGE_KEY = "page"  # the wiki page of a recently viewed item
TEXT_FORMATTING_RULE_KEY = "textFormattingRule"  # the text format a project's bodies are written in
COUNT_KEY = "count"  # how many objects match; how many a page holds
SIZE_KEY = "size"  # a file's size in bytes
COMMENT_KEY = "comment"  # the comment an issue update posts

#===------------------------------------------------------------------------===#
# Form and query parameters Backlog takes
#===------------------------------------------------------------------------===#

API_KEY_KEY = "apiKey"  # the API key every request carries
OFFSET_KEY = "offset"  # how many rows to skip
SORT_KEY = "sort"  # the field to sort by
ORDER_KEY = "order"  # the sort order
MIN_ID_KEY = "minId"  # the lowest id to return
MAX_ID_KEY = "maxId"  # the highest id to return
ACTIVITY_TYPE_IDS_KEY = "activityTypeId[]"  # the activity types to return
PROJECT_ID_KEY = "projectId"  # the project an object is created in
NOTIFIED_USER_IDS_KEY = "notifiedUserId[]"  # the users a comment notifies
ATTACHMENT_IDS_KEY = "attachmentId[]"  # the staged files a write attaches
MAIL_NOTIFY_KEY = "mailNotify"  # whether a wiki change emails the project
DESCRIPTION_KEY = "description"  # a milestone's or a custom field's description
COLOR_KEY = "color"  # an issue type's colour
RELEASE_DUE_DATE_KEY = "releaseDueDate"  # a milestone's release date
ARCHIVED_KEY = "archived"  # whether a milestone or a project is archived
TYPE_ID_KEY = "typeId"  # a custom field's type
REQUIRED_KEY = "required"  # whether a custom field must be filled
SUBSTITUTE_ISSUE_TYPE_ID_KEY = "substituteIssueTypeId"  # the type a deleted issue type's issues move to
PROJECT_ID_OR_KEY_KEY = "projectIdOrKey"  # the project whose wiki pages to list
RESOURCE_ALREADY_READ_KEY = "resourceAlreadyRead"  # whether a notification's issue was read
USER_ID_KEY = "userId"  # a watcher's user id
ISSUE_ID_KEY = "issueId"  # the issue to star
COMMENT_ID_KEY = "commentId"  # the comment to star; the comment a file came from or an answer names
WIKI_PAGE_ID_KEY = "wikiPageId"  # the wiki page to star
FILE_KEY = "file"  # the file of an upload

# Backlog's issue search parameters.
KEYWORD_KEY = "keyword"  # text to find in an issue's title and description, or in a wiki page's name
UPDATED_SINCE_KEY = "updatedSince"  # the earliest update date
UPDATED_UNTIL_KEY = "updatedUntil"  # the latest update date
CREATED_SINCE_KEY = "createdSince"  # the earliest creation date
CREATED_UNTIL_KEY = "createdUntil"  # the latest creation date
DUE_DATE_SINCE_KEY = "dueDateSince"  # the earliest due date
DUE_DATE_UNTIL_KEY = "dueDateUntil"  # the latest due date
PROJECT_IDS_KEY = "projectId[]"  # the projects to search in
ASSIGNEE_IDS_KEY = "assigneeId[]"  # the assignees to match
CREATED_USER_IDS_KEY = "createdUserId[]"  # the creators to match
STATUS_IDS_KEY = "statusId[]"  # the statuses to match
ISSUE_TYPE_IDS_KEY = "issueTypeId[]"  # the issue types to match
PRIORITY_IDS_KEY = "priorityId[]"  # the priorities to match
CATEGORY_IDS_KEY = "categoryId[]"  # the categories to match
MILESTONE_IDS_KEY = "milestoneId[]"  # the milestones to match
PARENT_ISSUE_IDS_KEY = "parentIssueId[]"  # the parent issues whose children to match

#===------------------------------------------------------------------------===#
# Keys of the tools' answers
#===------------------------------------------------------------------------===#

ERROR_KEY = "error"  # why a call or an item failed
TOTAL_KEY = "total"  # how many results an answer holds
ISSUES_KEY = "issues"  # the issues an answer holds
COMMENTS_KEY = "comments"  # each issue's comments
PARENT_KEY = "parent"  # an issue's parent
CHILDREN_KEY = "children"  # an issue's sub-tasks
FAILED_KEY = "failed"  # how many results failed
FIELDS_KEY = "fields"  # the form parameters an update changed
FAILURES_KEY = "failures"  # each failed key's error
ATTACHED_KEY = "attached"  # the names of the files a write attached
NOTIFIED_KEY = "notified"  # the names of the users a comment notified
DELETED_KEY = "deleted"  # how many issues were deleted
FIELDS_CHANGED_KEY = "fieldsChanged"  # the form parameters a comment changed
SAVED_KEY = "saved"  # the files saved into the stash
NOTE_KEY = "note"  # why an answer is empty
RESULTS_KEY = "results"  # a batch's results, one for each item
IMAGE_KEY = "image"  # the number of the image block a batch result moved out
IMAGES_KEY = "images"  # the numbers of the image blocks a batch result moved out
STASH_FOLDER_KEY = "stash_folder"  # this run's stash folder
FILES_KEY = "files"  # the files of a listing
UPLOAD_ALLOWLIST_KEY = "upload_allowlist"  # the folders local files may be uploaded from
REMOVED_KEY = "removed"  # the handles, or how many files, were removed
TRUNCATED_KEY = "truncated"  # whether a text view was cut short
TEXT_KEY = "text"  # a text file's text
FOLDER_KEY = "folder"  # the folder a listing lists
MODIFIED_KEY = "modified"  # when a file last changed
SERVER_VERSION_KEY = "server_version"  # this server's version
DEFAULT_KEY = "default"  # the default source's name
SOURCES_KEY = "sources"  # the configured sources
HOST_KEY = "host"  # a source's host
CONTENT_TYPE_KEY = "content_type"  # a downloaded file's MIME type
SIZE_BYTES_KEY = "size_bytes"  # a downloaded file's size
DATA_BASE64_KEY = "data_base64"  # a downloaded file's bytes, in base64
AUTHOR_KEY = "author"  # who wrote a comment
ATTACHMENTS_KEY = "attachments"  # the files a comment attached
ISSUE_SUMMARY_KEY = "issueSummary"  # the title of a notification's issue
HANDLE_KEY = "handle"  # a stashed file's handle
MIME_KEY = "mime"  # a stashed file's MIME type
PATH_KEY = "path"  # a stashed file's path on disk
ORIGIN_KEY = "origin"  # where a stashed file came from
SOURCE_KEY = "source"  # the source a stashed file came from
WIKI_KEY = "wiki"  # the wiki page a stashed file came from
ATTACHMENT_ID_KEY = "attachmentId"  # the attachment a stashed file came from
URL_KEY = "url"  # the URL a stashed file came from
WRITTEN_BY_KEY = "written_by"  # who wrote a stashed file

#===------------------------------------------------------------------------===#
# Ticket field names, as configs/issue_fields.json and the tools' arguments spell them
#===------------------------------------------------------------------------===#

SUMMARY_FIELD_KEY = "summary"  # 件名
DESCRIPTION_FIELD_KEY = "description"  # 詳細
STATUS_FIELD_KEY = "status"  # 状態
ASSIGNEE_FIELD_KEY = "assignee"  # 担当者
PRIORITY_FIELD_KEY = "priority"  # 優先度
ISSUE_TYPE_FIELD_KEY = "issue_type"  # 種別
RESOLUTION_FIELD_KEY = "resolution"  # 完了理由
MILESTONE_FIELD_KEY = "milestone"  # マイルストーン
CATEGORY_FIELD_KEY = "category"  # カテゴリー
VERSION_FIELD_KEY = "version"  # 発生バージョン
START_DATE_FIELD_KEY = "start_date"  # 開始日
DUE_DATE_FIELD_KEY = "due_date"  # 期限日
ESTIMATED_HOURS_FIELD_KEY = "estimated_hours"  # 予定時間
ACTUAL_HOURS_FIELD_KEY = "actual_hours"  # 実績時間
PARENT_ISSUE_ID_FIELD_KEY = "parent_issue_id"  # 親課題

# Metadata kinds of configs/backlog_api_config.json that the code asks for by name.
PROJECT_KIND_KEY = "project"  # the project itself
USERS_KIND_KEY = "users"  # the project's members
ISSUE_TYPES_KIND_KEY = "issue_types"  # the project's issue types
CATEGORIES_KIND_KEY = "categories"  # the project's categories
MILESTONES_KIND_KEY = "milestones"  # the project's milestones
CUSTOM_FIELDS_KIND_KEY = "custom_fields"  # the project's custom fields

#===------------------------------------------------------------------------===#
# Fixed values
#===------------------------------------------------------------------------===#

TRUE_TEXT = "true"  # true, as Backlog's forms and queries take it
FALSE_TEXT = "false"  # false, as Backlog's forms and queries take it
DESCENDING_TEXT = "desc"  # newest first
ASCENDING_TEXT = "asc"  # oldest first
BACKLOG_FORMAT_TEXT = "backlog"  # the text format with Backlog's own markup
MARKDOWN_FORMAT_TEXT = "markdown"  # the text format with Markdown
ATTACHMENT_TEXT = "attachment"  # the field a change-log entry names when it attached a file
MODEL_TEXT = "model"  # who wrote a stashed file that Claude wrote

#===------------------------------------------------------------------------===#
# Values of the tools' fixed arguments
#===------------------------------------------------------------------------===#

ALL_TEXT = "all"  # every kind, or every status
LIST_TEXT = "list"  # an action that lists
ADD_TEXT = "add"  # an action that adds
CREATE_TEXT = "create"  # an action that creates
UPDATE_TEXT = "update"  # an action that changes
DELETE_TEXT = "delete"  # an action that deletes
VIEW_TEXT = "view"  # an action that shows a stashed file
REMOVE_TEXT = "remove"  # an action that removes stashed files
CLEAR_TEXT = "clear"  # an action that empties the stash
LIST_DIR_TEXT = "list_dir"  # an action that lists a local folder
PROJECT_TEXT = "project"  # the activity of the source's project
SPACE_TEXT = "space"  # the activity of the whole space
ISSUE_TEXT = "issue"  # an issue's attachments
WIKI_TEXT = "wiki"  # a wiki page's attachments
ISSUES_TEXT = "issues"  # recently viewed issues
WIKIS_TEXT = "wikis"  # recently viewed wiki pages
CHILDREN_TEXT = "children"  # an issue's sub-tasks
PARENT_TEXT = "parent"  # an issue's parent
BOTH_TEXT = "both"  # an issue's parent and sub-tasks
CATEGORY_TEXT = "category"  # a project setting: a category
ISSUE_TYPE_TEXT = "issue_type"  # a project setting: an issue type
MILESTONE_TEXT = "milestone"  # a project setting: a milestone
CUSTOM_FIELD_TEXT = "custom_field"  # a project setting: a custom field
PROJECTS_TEXT = "projects"  # a metadata kind outside 'all': every project the API key can see
MYSELF_TEXT = "myself"  # a metadata kind outside 'all': the API user's own profile
