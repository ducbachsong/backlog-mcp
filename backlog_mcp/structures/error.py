"""error.py: the server's one exception, and every message it can carry.

Code reports a problem by raising Error with one of the general messages below, followed by what is particular to this
case. The batch-mode wrapper every tool runs in catches it and answers {'error': message}. Claude reads these messages,
so a message may say how to recover.
"""

#===------------------------------------------------------------------------===#
# Messages
#===------------------------------------------------------------------------===#

# The value is not an issue key or a numeric issue id.
NOT_AN_ISSUE_KEY = "not an issue key like PROJECT-123"
# More distinct issue keys than one call may act on.
TOO_MANY_ISSUE_KEYS = "too many issue keys for one call; split them across several calls or use items"
# More batch items than one call may run.
TOO_MANY_ITEMS = "too many items for one call"
# A batch item that is not a JSON object.
NOT_AN_OBJECT = "each item must be an object of this tool's arguments"
# A batch item names an argument the tool does not have.
UNKNOWN_ARGUMENT = "unknown argument"
# The arguments do not match the tool's signature.
INVALID_ARGUMENTS = "invalid arguments"
# An argument the call needs was not given.
REQUIRED = "argument required"
# None, or more than one, of several arguments that exclude each other was given.
PASS_ONE_OF = "pass exactly one of these arguments"
# An argument was given in a call where it has no meaning.
NOT_ALLOWED_HERE = "argument not allowed in this call"
# A value is not one of those the argument accepts.
UNKNOWN_VALUE = "unknown value"
# No option of a ticket field matches the name given.
NOTHING_MATCHES = "no option matches"
# More than one option of a ticket field matches the name given.
SEVERAL_MATCH = "several options match; pass the full name or the id"
# A field named in clear_fields cannot be blanked out.
CANNOT_CLEAR = "this field cannot be cleared"
# A mentioned user id is not a member of the project.
NOT_PROJECT_MEMBER = "user ids are not members of the project"
# An update call that would change nothing.
NOTHING_TO_UPDATE = "nothing to update"
# The project has no issue type to give a new issue.
NO_ISSUE_TYPES = "the project has no issue types"
# A wiki page id that is not a number.
NOT_A_WIKI_PAGE_ID = "not a wiki page id (a number)"
# A source name that .env does not configure.
UNKNOWN_SOURCE = "source not configured"
# An endpoint path that could reach a different endpoint or add query parameters.
BAD_ENDPOINT = "endpoint path not allowed"
# A request to Backlog that failed in a way requests does not describe.
REQUEST_FAILED = "the request failed"
# A file larger than the per-file limit.
FILE_TOO_LARGE = "file larger than the BACKLOG_MCP_MAX_FILE_MB limit"
# A file that would take the stash over its total limit.
STASH_FULL = "the stash is full (BACKLOG_MCP_STASH_MAX_MB); remove files with manage_files first"
# A stash handle that names no stashed file.
UNKNOWN_HANDLE = ("no stashed file with this handle; handles last only while the server runs, so list them with "
                  "manage_files(action='list') or fetch the file again")
# A local path outside every folder files may be uploaded from.
OUTSIDE_UPLOAD_FOLDERS = ("outside the folders files may be uploaded from; move the file into one of them or extend "
                          "BACKLOG_MCP_UPLOAD_DIRS")
# A folder alias whose folder is not among the upload folders.
NOT_AN_UPLOAD_FOLDER = "no such folder among the upload folders"
# A local path that names no file.
NO_SUCH_FILE = "no such file"
# A local path that names no folder.
NOT_A_FOLDER = "not a folder"
# Text given as base64 that does not decode.
NOT_BASE64 = "not valid base64"
# A URL whose scheme is not http or https.
NOT_A_WEB_URL = "only http:// and https:// URLs can be fetched"
# A URL whose host name does not resolve.
UNKNOWN_HOST = "cannot resolve the host"
# A URL whose host resolves to a loopback, private or link-local address.
NOT_PUBLIC_ADDRESS = "the host resolves to a non-public address; download the file by hand and pass its path instead"
# A download that failed.
DOWNLOAD_FAILED = "the download failed"
# A download that kept redirecting.
TOO_MANY_REDIRECTS = "too many redirects"

#===------------------------------------------------------------------------===#
# How a message and its details are joined
#===------------------------------------------------------------------------===#

# What goes between the message and its first detail.
MESSAGE_SEPARATOR = ": "
# What goes between one detail and the next.
DETAIL_SEPARATOR = ", "

#===------------------------------------------------------------------------===#
# The error
#===------------------------------------------------------------------------===#


class Error(Exception):
    """An error the server reports: one of this module's messages, then the details of this case."""

    def __init__(self, message: str, *details) -> None:
        """Makes the error "message: detail, detail, ..."."""
        text = _join_details(message, details)
        Exception.__init__(self, text)


def _join_details(message: str, details: tuple) -> str:
    """Returns the message with the details after it."""
    if not details:
        return message
    detail_texts = []
    for detail in details:
        detail_text = str(detail)
        detail_texts.append(detail_text)
    joined_details = DETAIL_SEPARATOR.join(detail_texts)
    return message + MESSAGE_SEPARATOR + joined_details
