"""files.py: the tool for the local file stash, which keeps files between tool calls for a later upload.

Anything that should end up attached in Backlog but does not come from Backlog lands here: a file the user saved to
Downloads, something found on the web, or text the model wrote. stash.py holds the files and checks local paths.
"""

import base64
import binascii
import ipaddress
import mimetypes
import os
import re
import socket
from typing import Literal
from urllib.parse import unquote, urljoin, urlparse

import requests

from .. import config, stash
from ..api import scrub_secrets
from ..app import mcp
from ..batch import batch_in_order
from ..json_names import (
    ADD_TEXT, CLEAR_TEXT, FILES_KEY, FOLDER_KEY, LIST_DIR_TEXT, LIST_TEXT, MODEL_TEXT, NAME_KEY, REMOVE_TEXT,
    REMOVED_KEY, STASH_FOLDER_KEY, TEXT_KEY, TRUNCATED_KEY, UPLOAD_ALLOWLIST_KEY, URL_KEY, VIEW_TEXT, WRITTEN_BY_KEY,
)
from ..structures.error import (
    DOWNLOAD_FAILED, NOT_A_FOLDER, NOT_A_WEB_URL, NOT_AN_UPLOAD_FOLDER, NOT_BASE64, NOT_PUBLIC_ADDRESS,
    OUTSIDE_UPLOAD_FOLDERS, PASS_ONE_OF, REQUIRED, TOO_MANY_REDIRECTS, UNKNOWN_HOST, Error,
)
from ..structures.local_file import LocalFile
from ..structures.stash_entry import StashEntry
from .attachments import decode_attachment

# The schemes a URL download takes, with the port each uses when the URL names none.
WEB_PORTS = {"http": 80, "https": 443}
# What separates an IPv6 address from its scope id.
SCOPE_ID_SEPARATOR = "%"
# The headers a URL download reads and sends.
CONTENT_DISPOSITION_HEADER = "Content-Disposition"
CONTENT_TYPE_HEADER = "Content-Type"
LOCATION_HEADER = "Location"
USER_AGENT_HEADER = "User-Agent"
# The filename in a Content-Disposition header: the encoded form first, then the plain one.
ENCODED_FILENAME_PATTERN = re.compile(r"filename\*=(?:UTF-8'')?([^;]+)", re.IGNORECASE)
PLAIN_FILENAME_PATTERN = re.compile(r'filename="?([^";]+)', re.IGNORECASE)
# The name a download gets when neither its headers nor its URL give one.
FALLBACK_DOWNLOAD_NAME = "download"
# The first HTTP status that means a download failed.
FIRST_ERROR_STATUS = 400
# What a filename with an extension holds.
EXTENSION_MARK = "."
# The folder list_dir lists when it is given this name, or none.
STASH_FOLDER_NAME = "stash"
# The short names list_dir takes for upload folders, and the folder each stands for.
FOLDER_ALIASES = {"downloads": "Downloads", "desktop": "Desktop"}
# The characters a folder path may end with.
FOLDER_END_CHARACTERS = "\\/"
# How text is turned into bytes and back, and what stands for a byte that is not text.
TEXT_ENCODING = "utf-8"
DECODE_ERRORS = "replace"
# How a stashed file is opened for viewing.
READ_BYTES_MODE = "rb"
# What separates the handles of a remove.
HANDLE_SEPARATOR = ","
# The arguments an error names.
ADD_SOURCE_ARGUMENTS = "path, url, text, data_base64"
FILENAME_ARGUMENT = "filename"
HANDLE_ARGUMENT = "handle"
DATA_BASE64_ARGUMENT = "data_base64"


@mcp.tool()
@batch_in_order
def manage_files(action: Literal[LIST_TEXT, ADD_TEXT, VIEW_TEXT, REMOVE_TEXT, CLEAR_TEXT, LIST_DIR_TEXT], handle: str = "", path: str = "", url: str = "", text: str = "", data_base64: str = "", filename: str = "", folder: str = "", limit: int = 20):
    """The local file stash: files kept for this session so they can be attached
    to Backlog later. Every stashed file has a handle ('f1') that add_comment /
    create_issue / update_issues / manage_wiki_page accept in `attachments`.
    Files from Backlog are stashed with get_attachments(save=True); use this
    tool for everything else. The stash is deleted when the server stops.

    Images pasted into the chat cannot be captured — their bytes never reach
    tools. Ask the user to save the image (e.g. to Downloads) and use
    action='list_dir', folder='downloads' to find it.

    Args:
        action: 'list'     — stashed files, plus the stash folder path.
                'add'      — stash one file from exactly one of: `path` (a local
                             file inside the upload allowlist), `url` (public
                             http/https download), `text` (content you wrote, needs
                             `filename`, e.g. 'notes.md'), or `data_base64` (small
                             binary, needs `filename`).
                'view'     — show a stashed file: images inline, text as text.
                'remove'   — delete stashed file(s); `handle` may be comma-separated.
                'clear'    — delete every stashed file.
                'list_dir' — newest files in an allowed folder, to find what the
                             user saved. `folder`: 'downloads', 'desktop', 'stash',
                             or a path inside the allowlist.
        handle: Stash handle for view / remove.
        path, url, text, data_base64: Source for action='add' (pass exactly one).
        filename: Name to store under. Required with text / data_base64; optional
                  override for path / url. Backlog shows this name, and inline
                  image references match on it.
        folder: Folder for list_dir.
        limit: Max files for list_dir (default 20).

    Returns:
        add — {'handle', 'name', 'size', 'mime', 'path', 'origin'}.
        list — {'stash_folder', 'files': [...same shape...], 'upload_allowlist'}.
        view — image content, {'name', 'text'}, or file metadata.
        remove / clear — {'removed': [...]} / {'removed': count}.
        list_dir — {'folder', 'files': [{'path', 'name', 'size', 'modified'}]}.
        Any failure — {'error': message}.
    """
    if action == LIST_TEXT:
        return _list_stash()
    if action == ADD_TEXT:
        return _add_file(path, url, text, data_base64, filename)
    if action == VIEW_TEXT:
        return _view_file(handle)
    if action == REMOVE_TEXT:
        return _remove_files(handle)
    if action == CLEAR_TEXT:
        removed_count = stash.clear()
        return {REMOVED_KEY: removed_count}
    stripped_folder = folder.strip()
    return _list_folder(stripped_folder, limit)


def _list_stash() -> dict:
    """Returns the stash folder, every stashed file, and the folders local files may come from."""
    stash_folder = stash.make_stash_folder()
    stash_entries = stash.list_entries()
    files = []
    for stash_entry in stash_entries:
        entry_answer = stash_entry.make_answer()
        files.append(entry_answer)
    allowed_folders = stash.list_allowed_folders()
    return {STASH_FOLDER_KEY: stash_folder, FILES_KEY: files, UPLOAD_ALLOWLIST_KEY: allowed_folders}


def _add_file(path: str, url: str, text: str, data_base64: str, filename: str) -> dict:
    """Stashes one file from exactly one of a local path, a URL, text, or base64, and returns its entry."""
    file_sources = [path, url, text, data_base64]
    given_count = 0
    for file_source in file_sources:
        if file_source:
            given_count = given_count + 1
    if given_count != 1:
        raise Error(PASS_ONE_OF, ADD_SOURCE_ARGUMENTS)
    if path:
        stash_entry = stash.put_file(path, filename)
    elif url:
        stripped_url = url.strip()
        stash_entry = _fetch_url(stripped_url, filename)
    else:
        stash_entry = _stash_written_file(text, data_base64, filename)
    return stash_entry.make_answer()


def _view_file(handle: str):
    """Returns a stashed file to look at: its text, an image block, or its details when it is neither."""
    stash_entry = stash.get(handle)
    mime_type = stash_entry.get_mime_type()
    file_types = config.FILE_TYPE_CONFIG
    if file_types.is_text_mime_type(mime_type):
        return _view_text(stash_entry)
    image_view_bytes = config.SERVER_CONFIG.get_image_view_megabytes() * stash.BYTES_PER_MEGABYTE
    is_image = file_types.is_image_mime_type(mime_type)
    if is_image and stash_entry.get_size_bytes() <= image_view_bytes:
        path = stash_entry.get_path()
        with open(path, READ_BYTES_MODE) as file:
            data = file.read()
        return decode_attachment(data, mime_type)
    return stash_entry.make_answer()


def _remove_files(handle: str) -> dict:
    """Deletes the stashed files of a comma-separated list of handles, and returns their handles."""
    handles = []
    parts = handle.split(HANDLE_SEPARATOR)
    for part in parts:
        stripped_handle = part.strip()
        if stripped_handle:
            handles.append(stripped_handle)
    if not handles:
        raise Error(REQUIRED, HANDLE_ARGUMENT, "for action='remove'")
    removed_handles = []
    for stash_handle in handles:
        stash_entry = stash.remove(stash_handle)
        removed_handle = stash_entry.get_handle()
        removed_handles.append(removed_handle)
    return {REMOVED_KEY: removed_handles}


def _list_folder(folder: str, limit: int) -> dict:
    """Returns the newest files of an allowed folder: all of the stash's, the top level of any other."""
    listed_folder = _find_listed_folder(folder)
    if not os.path.isdir(listed_folder):
        raise Error(NOT_A_FOLDER, f"{folder!r}")
    # Each stashed file sits in a folder of its own, so the stash is listed in full; a user's folder only at its top.
    if _is_stash_folder_name(folder):
        local_files = _collect_all_files(listed_folder)
    else:
        local_files = _collect_top_files(listed_folder)
    local_files.sort(key=LocalFile.get_modified_time, reverse=True)
    max_files = config.SERVER_CONFIG.get_folder_listing_max_files()
    limited_count = min(limit, max_files)
    shown_count = max(1, limited_count)
    files = []
    for local_file in local_files[:shown_count]:
        file_answer = local_file.make_answer()
        files.append(file_answer)
    return {FOLDER_KEY: listed_folder, FILES_KEY: files}


def _fetch_url(url: str, filename: str) -> StashEntry:
    """Downloads a public URL into the stash, checking every redirect again, and returns the file's entry."""
    max_redirects = config.SERVER_CONFIG.get_max_redirects()
    redirect_counts = range(max_redirects)
    for redirect_count in redirect_counts:
        _check_public_url(url)
        response = _send_download_request(url)
        if response.is_redirect:
            location = response.headers.get(LOCATION_HEADER, "")
            url = urljoin(url, location)
            response.close()
            continue
        try:
            return _stash_download(response, url, filename)
        finally:
            response.close()
    scrubbed_url = scrub_secrets(url)
    raise Error(TOO_MANY_REDIRECTS, scrubbed_url)


def _stash_written_file(text: str, data_base64: str, filename: str) -> StashEntry:
    """Stashes text, or base64 bytes, the model wrote under the filename given, and returns the file's entry."""
    if not filename:
        raise Error(REQUIRED, FILENAME_ARGUMENT, "with text or data_base64")
    if text:
        data = text.encode(TEXT_ENCODING)
    else:
        data = _decode_base64(data_base64)
    origin = {WRITTEN_BY_KEY: MODEL_TEXT}
    return stash.put_bytes(filename, data, "", origin)


def _view_text(stash_entry: StashEntry) -> dict:
    """Returns a stashed text file's name and text, cut to the view's length, and whether it was cut."""
    view_length = config.SERVER_CONFIG.get_text_view_length()
    path = stash_entry.get_path()
    # One byte more than is shown tells whether the file is longer.
    with open(path, READ_BYTES_MODE) as file:
        data = file.read(view_length + 1)
    shown_data = data[:view_length]
    text = shown_data.decode(TEXT_ENCODING, errors=DECODE_ERRORS)
    filename = stash_entry.get_filename()
    view = {NAME_KEY: filename, TEXT_KEY: text}
    if len(data) > view_length:
        view[TRUNCATED_KEY] = True
    return view


def _find_listed_folder(folder: str) -> str:
    """Returns the folder list_dir names: the stash, an upload folder by its short name, or a path in an allowed one."""
    if _is_stash_folder_name(folder):
        return stash.make_stash_folder()
    lower_folder = folder.lower()
    if lower_folder in FOLDER_ALIASES:
        folder_name = FOLDER_ALIASES[lower_folder]
        return _find_upload_folder(folder_name)
    expanded_folder = os.path.expanduser(folder)
    real_folder = os.path.realpath(expanded_folder)
    allowed_folders = stash.list_allowed_folders()
    for allowed_folder in allowed_folders:
        if stash.is_inside(real_folder, allowed_folder):
            return real_folder
    raise Error(OUTSIDE_UPLOAD_FOLDERS, f"{folder!r}", f"allowed: {allowed_folders}")


def _is_stash_folder_name(folder: str) -> bool:
    """Whether list_dir's folder names the stash: 'stash', or nothing."""
    lower_folder = folder.lower()
    return not folder or lower_folder == STASH_FOLDER_NAME


def _collect_all_files(folder: str) -> list[LocalFile]:
    """Returns every file in the folder and the folders below it."""
    local_files = []
    folder_walk = os.walk(folder)
    for walk_step in folder_walk:
        walk_folder = walk_step[0]
        filenames = walk_step[2]
        for filename in filenames:
            path = os.path.join(walk_folder, filename)
            _add_local_file(local_files, path)
    return local_files


def _collect_top_files(folder: str) -> list[LocalFile]:
    """Returns the files at the folder's top level."""
    local_files = []
    names = os.listdir(folder)
    for name in names:
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            _add_local_file(local_files, path)
    return local_files


def _check_public_url(url: str) -> None:
    """Raises an error for a URL that is not http or https, or whose host has an address that is not public."""
    # Ticket text can steer the model, so a URL download must not become a way to pull intranet or cloud metadata
    # content into a Backlog attachment.
    parsed_url = urlparse(url)
    host = parsed_url.hostname
    if parsed_url.scheme not in WEB_PORTS or not host:
        scrubbed_url = scrub_secrets(url)
        raise Error(NOT_A_WEB_URL, scrubbed_url)
    port = parsed_url.port or WEB_PORTS[parsed_url.scheme]
    try:
        address_infos = socket.getaddrinfo(host, port)
    except socket.gaierror as error:
        raise Error(UNKNOWN_HOST, f"{host!r}", error) from None
    for address_info in address_infos:
        socket_address = address_info[4]
        address_text = socket_address[0]
        address_parts = address_text.split(SCOPE_ID_SEPARATOR)
        address = ipaddress.ip_address(address_parts[0])
        if not address.is_global:
            raise Error(NOT_PUBLIC_ADDRESS, f"{host!r}", address)


def _send_download_request(url: str) -> requests.Response:
    """Sends a GET for a URL without following redirects, and returns the response to read in pieces."""
    server_config = config.SERVER_CONFIG
    headers = {USER_AGENT_HEADER: server_config.get_user_agent()}
    timeout_seconds = server_config.get_request_timeout_seconds()
    try:
        return requests.get(url, stream=True, timeout=timeout_seconds, allow_redirects=False, headers=headers)
    except requests.exceptions.RequestException as error:
        message = scrub_secrets(error)
        raise Error(DOWNLOAD_FAILED, message) from None


def _stash_download(response: requests.Response, url: str, filename: str) -> StashEntry:
    """Writes a download into the stash under the filename given, or its own, and returns the file's entry."""
    scrubbed_url = scrub_secrets(url)
    if response.status_code >= FIRST_ERROR_STATUS:
        raise Error(DOWNLOAD_FAILED, f"HTTP {response.status_code}", scrubbed_url)
    content_type = response.headers.get(CONTENT_TYPE_HEADER)
    mime_type = stash.read_bare_mime_type(content_type)
    download_name = filename or _read_download_filename(response, url)
    # A name without an extension gets the one its type has, so Backlog and the stash can tell the type.
    if EXTENSION_MARK not in download_name and mime_type:
        extension = mimetypes.guess_extension(mime_type) or ""
        download_name = download_name + extension
    chunk_bytes = config.SERVER_CONFIG.get_download_chunk_bytes()
    chunks = response.iter_content(chunk_bytes)
    origin = {URL_KEY: scrubbed_url}
    try:
        return stash.write_stream(download_name, chunks, mime_type, origin)
    except requests.exceptions.RequestException as error:
        message = scrub_secrets(error)
        raise Error(DOWNLOAD_FAILED, message) from None


def _decode_base64(data_base64: str) -> bytes:
    """Returns the bytes base64 text holds; text that is not base64 raises an error."""
    try:
        return base64.b64decode(data_base64, validate=True)
    except (binascii.Error, ValueError):
        raise Error(NOT_BASE64, DATA_BASE64_ARGUMENT) from None


def _find_upload_folder(folder_name: str) -> str:
    """Returns the upload folder with the given name; an upload folder that is not there raises an error."""
    allowed_folders = stash.list_allowed_folders()
    for allowed_folder in allowed_folders:
        trimmed_folder = allowed_folder.rstrip(FOLDER_END_CHARACTERS)
        if os.path.basename(trimmed_folder) == folder_name:
            return allowed_folder
    raise Error(NOT_AN_UPLOAD_FOLDER, folder_name, f"allowed: {allowed_folders}")


def _add_local_file(local_files: list[LocalFile], path: str) -> None:
    """Adds a file's details to the list, unless it went or cannot be read since it was listed."""
    try:
        file_status = os.stat(path)
    except OSError:
        return
    local_file = LocalFile()
    local_file.set_path(path)
    local_file.set_size_bytes(file_status.st_size)
    local_file.set_modified_time(file_status.st_mtime)
    local_files.append(local_file)


def _read_download_filename(response: requests.Response, url: str) -> str:
    """Returns a download's filename: from its Content-Disposition header, else from its URL's path."""
    content_disposition = response.headers.get(CONTENT_DISPOSITION_HEADER) or ""
    match = ENCODED_FILENAME_PATTERN.search(content_disposition) or PLAIN_FILENAME_PATTERN.search(content_disposition)
    if match:
        quoted_name = match.group(1)
        stripped_name = quoted_name.strip()
        return unquote(stripped_name)
    parsed_url = urlparse(url)
    url_name = os.path.basename(parsed_url.path)
    filename = unquote(url_name)
    return filename or FALLBACK_DOWNLOAD_NAME
