"""attachment_upload.py: turns a tool's `attachments` argument into the ids Backlog attaches files by.

An attachment is a stash handle ('f1') or the path of a local file in an upload folder. The write tools use this module
in three steps: `prepare` checks every attachment before anything is written, so a typo fails the call instead of
leaving a change half done; `embed_images` puts a reference to each image in the body, so it shows inline; and
`upload` stages each file in the space being written to, just before the write, which is what lets a file read from
one space be attached in another. Backlog takes a staged file once, so a tool that writes to several issues uploads
the files once for each issue.
"""

import re

from . import api, config, stash
from .json_names import ID_KEY, MARKDOWN_FORMAT_TEXT, BACKLOG_FORMAT_TEXT, PROJECT_KIND_KEY, TEXT_FORMATTING_RULE_KEY
from .structures.error import FILE_TOO_LARGE, Error
from .structures.stash_entry import StashEntry

# How a file is opened for upload: as bytes.
READ_BYTES_MODE = "rb"
# What separates the references added to a body, and the body from them.
LINE_BREAK = "\n"
PARAGRAPH_BREAK = "\n\n"


def prepare(attachments) -> list[StashEntry]:
    """Returns the stash entries of one attachment or a list of them, in order, once each; a bad one raises an error."""
    if not attachments:
        return []
    if isinstance(attachments, str):
        attachments = [attachments]
    entries = []
    paths = []
    max_file_bytes = stash.read_max_file_bytes()
    for attachment in attachments:
        attachment_text = str(attachment)
        reference = attachment_text.strip()
        if not reference:
            continue
        stash_entry = _find_entry(reference)
        if stash_entry.get_size_bytes() > max_file_bytes:
            filename = stash_entry.get_filename()
            raise Error(FILE_TOO_LARGE, f"{filename!r}")
        path = stash_entry.get_path()
        if path not in paths:
            paths.append(path)
            entries.append(stash_entry)
    return entries


def upload(source_name: str, entries: list[StashEntry]) -> list[int]:
    """Stages each file in the source's space, and returns the attachment ids in the same order."""
    attachment_ids = []
    for stash_entry in entries:
        path = stash_entry.get_path()
        with open(path, READ_BYTES_MODE) as file:
            data = file.read()
        filename = stash_entry.get_filename()
        mime_type = stash_entry.get_mime_type()
        attachment_json = api.upload_file(source_name, filename, data, mime_type)
        attachment_ids.append(attachment_json[ID_KEY])
    return attachment_ids


def embed_images(source_name: str, text: str, entries: list[StashEntry]) -> str:
    """Returns the text with a reference added for each image it does not show yet, in the project's text format."""
    # Backlog shows an attached image inline only when the body names it by filename: '![image][name]' in markdown,
    # '#image(name)' in backlog format. Text copied from another ticket usually holds those already, and they still
    # work, because files keep their names.
    images = _list_images(entries)
    if not images:
        return text
    project_json = api.read_metadata(source_name, PROJECT_KIND_KEY)
    text_format = project_json.get(TEXT_FORMATTING_RULE_KEY, MARKDOWN_FORMAT_TEXT)
    body = text or ""
    references = []
    for stash_entry in images:
        filename = stash_entry.get_filename()
        if _is_image_shown(body, filename):
            continue
        reference = _make_image_reference(text_format, filename)
        references.append(reference)
    if not references:
        return text
    reference_lines = LINE_BREAK.join(references)
    if not body:
        return reference_lines
    return body + PARAGRAPH_BREAK + reference_lines


def list_filenames(entries: list[StashEntry]) -> list[str]:
    """Returns the prepared files' names, for the 'attached' list of a tool's answer."""
    filenames = []
    for stash_entry in entries:
        filename = stash_entry.get_filename()
        filenames.append(filename)
    return filenames


def _find_entry(reference: str) -> StashEntry:
    """Returns the stash entry of a handle, or an entry for a local path in an upload folder."""
    if stash.HANDLE_PATTERN.match(reference):
        return stash.get(reference)
    return stash.make_local_entry(reference)


def _list_images(entries: list[StashEntry]) -> list[StashEntry]:
    """Returns the entries that are images."""
    images = []
    for stash_entry in entries:
        mime_type = stash_entry.get_mime_type()
        if config.FILE_TYPE_CONFIG.is_image_mime_type(mime_type):
            images.append(stash_entry)
    return images


def _is_image_shown(body: str, filename: str) -> bool:
    """Whether the body already names the file in an image reference of either text format."""
    escaped_name = re.escape(filename)
    reference_pattern = rf"\[{escaped_name}\]|#(?:image|thumbnail)\({escaped_name}\)"
    match = re.search(reference_pattern, body)
    return match is not None


def _make_image_reference(text_format: str, filename: str) -> str:
    """Returns the reference that shows an attached image inline, in the project's text format."""
    if text_format == BACKLOG_FORMAT_TEXT:
        return f"#image({filename})"
    return f"![image][{filename}]"
