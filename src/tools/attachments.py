"""attachments.py: the tool that lists, shows and saves the files attached to an issue or a wiki page."""

import base64
import functools
from typing import Literal

from mcp import types as mcp_types

from .. import api, config, stash
from ..api import USE_DEFAULT_SOURCE
from ..api.endpoints import (
    ISSUE_ATTACHMENT_ENDPOINT, ISSUE_ATTACHMENTS_ENDPOINT, ISSUE_COMMENT_ENDPOINT, WIKI_ATTACHMENT_ENDPOINT,
    WIKI_ATTACHMENTS_ENDPOINT,
)
from ..app import mcp
from ..batch import batch_in_parallel
from ..issue_keys import check_issue_key
from ..json_names import (
    ATTACHMENT_ID_KEY, COMMENT_ID_KEY, CONTENT_TYPE_KEY, DATA_BASE64_KEY, FAILURES_KEY, ID_KEY, ISSUE_TEXT,
    NAME_KEY, NOTE_KEY, SAVED_KEY, SIZE_BYTES_KEY, SIZE_KEY, SOURCE_KEY, TEXT_KEY, WIKI_TEXT,
)
from ..structures.error import FILE_TOO_LARGE, NOT_A_WIKI_PAGE_ID, NOT_ALLOWED_HERE, Error

# The endpoint that lists a target's files, and the one that downloads one of them, by kind of target.
ATTACHMENTS_ENDPOINTS = {ISSUE_TEXT: ISSUE_ATTACHMENTS_ENDPOINT, WIKI_TEXT: WIKI_ATTACHMENTS_ENDPOINT}
ATTACHMENT_ENDPOINTS = {ISSUE_TEXT: ISSUE_ATTACHMENT_ENDPOINT, WIKI_TEXT: WIKI_ATTACHMENT_ENDPOINT}
# The name a saved file gets when Backlog gives it none.
FALLBACK_ATTACHMENT_NAME = "attachment-{attachment_id}"
# The argument an error names when it does not fit the kind.
COMMENT_ID_ARGUMENT = "comment_id"
# The type of an MCP content block that holds an image.
IMAGE_CONTENT_TYPE = "image"
# How a text file's bytes are read, and what stands for a byte that is not text.
TEXT_ENCODING = "utf-8"
DECODE_ERRORS = "replace"
# What a downloaded file's pieces are joined with.
NO_BYTES = b""


@mcp.tool()
@batch_in_parallel
def get_attachments(target: str, source: str = USE_DEFAULT_SOURCE, kind: Literal[ISSUE_TEXT, WIKI_TEXT] = ISSUE_TEXT, attachment_id: int = 0, comment_id: int = 0, save: bool = False):
    """List, view, or save the files attached to an issue or wiki page.

    To copy files to another issue / comment / wiki page, call with save=True:
    the files are downloaded into the local stash and you get handles ('f1')
    to pass as `attachments` to add_comment / create_issue / update_issues /
    manage_wiki_page. The bytes never go through the conversation.

    Args:
        target: Issue key (kind='issue', e.g. 'PROJECT-123') or wiki page id
                (kind='wiki', e.g. '12345').
        source: Source name from get_sources. Empty = default source.
        kind: 'issue' (default) or 'wiki'.
        attachment_id: One attachment id. With save=False the file is returned
                       for viewing; with save=True it is stashed.
        comment_id: Issue comment id (get_comments shows which comments have
                    'attachments'). Selects exactly the files that comment
                    attached — listed with save=False, stashed with save=True.
        save: False (default) = list / view. True = download into the stash;
              with neither attachment_id nor comment_id, every file of the target.

    Returns:
        Listing — [{'id', 'name', 'size', 'created', ...}] ([{'id', 'name'}]
        for a comment).
        Viewing — images inline as viewable image content, text files as
        {'content_type', 'text'}, other binaries as
        {'content_type', 'size_bytes', 'data_base64'}.
        Saving — {'saved': [{'handle', 'name', 'size', 'mime', 'path', 'origin'}],
        'failures': {attachment id: error}}.
    """
    if comment_id and kind != ISSUE_TEXT:
        raise Error(NOT_ALLOWED_HERE, COMMENT_ID_ARGUMENT, "only with kind='issue'")
    checked_target = _check_target(kind, target)
    if save:
        return _save_attachments(source, kind, checked_target, attachment_id, comment_id)
    if attachment_id:
        return _view_attachment(source, kind, checked_target, attachment_id)
    if comment_id:
        return _list_comment_files(source, checked_target, comment_id)
    attachments_endpoint = ATTACHMENTS_ENDPOINTS[kind].format(target=checked_target)
    return api.get(source, attachments_endpoint)


def decode_attachment(data: bytes, content_type: str):
    """Returns a file in the form most use to the model: an image block, its text, or its bytes in base64."""
    mime_type = stash.read_bare_mime_type(content_type)
    file_types = config.FILE_TYPE_CONFIG
    # An image goes in a content block of its own, so the model can look at it.
    if file_types.is_image_mime_type(mime_type):
        encoded_data = _encode_base64(data)
        image = mcp_types.ImageContent(type=IMAGE_CONTENT_TYPE, data=encoded_data, mimeType=mime_type)
        return [image]
    if file_types.is_text_mime_type(mime_type):
        text = data.decode(TEXT_ENCODING, errors=DECODE_ERRORS)
        return {CONTENT_TYPE_KEY: mime_type, TEXT_KEY: text}
    encoded_data = _encode_base64(data)
    size_bytes = len(data)
    return {CONTENT_TYPE_KEY: mime_type, SIZE_BYTES_KEY: size_bytes, DATA_BASE64_KEY: encoded_data}


def _check_target(kind: str, target: str) -> str:
    """Returns the checked issue key or wiki page id; anything else raises an error, because it goes into a URL."""
    if kind == ISSUE_TEXT:
        return check_issue_key(target)
    target_text = str(target)
    wiki_id = target_text.strip()
    if not wiki_id.isdigit():
        raise Error(NOT_A_WIKI_PAGE_ID, f"{wiki_id!r}")
    return wiki_id


def _save_attachments(source: str, kind: str, target: str, attachment_id: int, comment_id: int) -> dict:
    """Downloads a target's files into the stash: one file, a comment's files, or all; each fails on its own."""
    attachments_endpoint = ATTACHMENTS_ENDPOINTS[kind].format(target=target)
    attachments = api.get(source, attachments_endpoint)
    attachments_by_id = _map_by_id(attachments)
    if attachment_id:
        wanted_attachments = [attachments_by_id.get(attachment_id) or {ID_KEY: attachment_id}]
    elif comment_id:
        comment_files = _list_comment_files(source, target, comment_id)
        if not comment_files:
            return {SAVED_KEY: [], FAILURES_KEY: {}, NOTE_KEY: f"Comment {comment_id} attached no files"}
        wanted_attachments = _find_listed_attachments(comment_files, attachments_by_id)
    else:
        wanted_attachments = attachments
    wanted_by_id = _map_by_id(wanted_attachments)
    origin = _make_origin(source, kind, target, comment_id)
    save_attachment = functools.partial(_save_attachment, source, kind, target, origin, wanted_by_id)
    wanted_ids = list(wanted_by_id)
    results = api.run_in_parallel(wanted_ids, save_attachment)
    parallel_outcome = api.split_results(wanted_ids, results)
    successes = parallel_outcome.get_successes()
    saved_answers = successes.values()
    saved = list(saved_answers)
    failures = parallel_outcome.get_failures()
    return {SAVED_KEY: saved, FAILURES_KEY: failures}


def _view_attachment(source: str, kind: str, target: str, attachment_id: int):
    """Downloads one of a target's files, and returns it in the form most use to the model."""
    attachment_endpoint = ATTACHMENT_ENDPOINTS[kind].format(target=target, attachment_id=attachment_id)
    with api.open_download(source, attachment_endpoint) as download:
        chunks = download.get_chunks()
        data = NO_BYTES.join(chunks)
        content_type = download.get_content_type()
    return decode_attachment(data, content_type)


def _list_comment_files(source: str, issue_key: str, comment_id: int) -> list:
    """Returns the files one comment attached, each as {'id', 'name'}."""
    comment_endpoint = ISSUE_COMMENT_ENDPOINT.format(issue_key=issue_key, comment_id=comment_id)
    comment_json = api.get(source, comment_endpoint)
    return api.list_comment_attachments(comment_json)


def _encode_base64(data: bytes) -> str:
    """Returns the bytes in base64, as text."""
    encoded_bytes = base64.b64encode(data)
    return encoded_bytes.decode()


def _map_by_id(attachments: list) -> dict:
    """Returns the attachments by their id."""
    attachments_by_id = {}
    for attachment_json in attachments:
        attachment_id = attachment_json[ID_KEY]
        attachments_by_id[attachment_id] = attachment_json
    return attachments_by_id


def _find_listed_attachments(comment_files: list, attachments_by_id: dict) -> list:
    """Returns each comment file's full record from the target's listing, or the comment's own when it is not there."""
    wanted_attachments = []
    for comment_file_json in comment_files:
        comment_file_id = comment_file_json[ID_KEY]
        attachment_json = attachments_by_id.get(comment_file_id) or comment_file_json
        wanted_attachments.append(attachment_json)
    return wanted_attachments


def _make_origin(source: str, kind: str, target: str, comment_id: int) -> dict:
    """Returns where the saved files come from: the source, the issue or wiki page, and the comment if there is one."""
    source_name = api.resolve_source_name(source)
    origin = {SOURCE_KEY: source_name, kind: target}
    if comment_id:
        origin[COMMENT_ID_KEY] = comment_id
    return origin


def _save_attachment(source: str, kind: str, target: str, origin: dict, wanted_by_id: dict, attachment_id: int) -> dict:
    """Downloads one attachment straight into the stash, and returns its entry as the tools answer with it."""
    attachment_json = wanted_by_id[attachment_id]
    size_bytes = attachment_json.get(SIZE_KEY) or 0
    attachment_name = attachment_json.get(NAME_KEY)
    # A file Backlog says is too large is refused before it is downloaded.
    if size_bytes > stash.read_max_file_bytes():
        raise Error(FILE_TOO_LARGE, f"{attachment_name!r}")
    filename = attachment_name or FALLBACK_ATTACHMENT_NAME.format(attachment_id=attachment_id)
    attachment_origin = dict(origin)
    attachment_origin[ATTACHMENT_ID_KEY] = attachment_id
    attachment_endpoint = ATTACHMENT_ENDPOINTS[kind].format(target=target, attachment_id=attachment_id)
    with api.open_download(source, attachment_endpoint) as download:
        chunks = download.get_chunks()
        content_type = download.get_content_type()
        stash_entry = stash.write_stream(filename, chunks, content_type, attachment_origin)
    return stash_entry.make_answer()
