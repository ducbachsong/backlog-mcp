"""stash.py: the folder that holds files between tool calls.

Files downloaded from Backlog, fetched from a URL, or written by the model are kept here under short handles ('f1',
'f2'). Tools hand each other handles, not bytes, so a file copied from one ticket to another never passes through the
model's context: the upload reads it straight from disk.

The folder belongs to this server process and is deleted when it exits. Folders a killed run left behind are removed
at startup once nothing in them has changed for stash_stale_hours (configs/server_config.json).

`resolve_local_path` is the only way a path a caller gives reaches the disk, and it refuses anything outside the
upload folders and the stash folder. Ticket text can steer the model, so the model must not be able to read and upload
any file on the user's machine.
"""

import atexit
import itertools
import mimetypes
import os
import re
import shutil
import threading
import time
from typing import Iterable, Iterator, Optional

from . import config
from .json_names import PATH_KEY
from .structures.error import FILE_TOO_LARGE, NO_SUCH_FILE, OUTSIDE_UPLOAD_FOLDERS, STASH_FULL, UNKNOWN_HANDLE, Error
from .structures.stash_entry import StashEntry

# Bytes in a megabyte, to turn the limits given in megabytes into bytes.
BYTES_PER_MEGABYTE = 1024 * 1024
# Seconds in an hour, to turn stash_stale_hours into seconds.
SECONDS_PER_HOUR = 3600
# What a stash handle starts with, before its number.
HANDLE_PREFIX = "f"
# A stash handle: the prefix, then a number.
HANDLE_PATTERN = re.compile(r"^f\d+$")
# What separates the folders of a path, on Windows and elsewhere.
FOLDER_SEPARATOR_PATTERN = re.compile(r"[\\/]")
# The characters Windows refuses in a filename, and what each becomes.
UNSAFE_FILENAME_CHARACTERS = re.compile(r'[<>:"|?*\x00-\x1f]')
SAFE_REPLACEMENT = "_"
# The characters Windows drops from a filename's ends.
FILENAME_END_CHARACTERS = " ."
# The name a file gets when nothing of its own name is left.
FALLBACK_FILENAME = "file"
# What separates a Content-Type's MIME type from its parameters.
CONTENT_TYPE_PARAMETER_SEPARATOR = ";"
# The quotes a pasted path may come in.
PATH_QUOTE = '"'
# How files are opened: to write bytes, and to read them.
WRITE_BYTES_MODE = "wb"
READ_BYTES_MODE = "rb"
# What separates the allowed folders in an error.
FOLDER_LIST_SEPARATOR = "; "


def make_stash_folder() -> str:
    """Returns this run's stash folder, creating it the first time."""
    os.makedirs(_STASH_FOLDER, exist_ok=True)
    return _STASH_FOLDER


def read_max_file_bytes() -> int:
    """Returns the largest file that may be stashed or uploaded, in bytes."""
    max_file_bytes = config.MAX_FILE_MEGABYTES * BYTES_PER_MEGABYTE
    return int(max_file_bytes)


def make_safe_filename(filename: str) -> str:
    """Returns a filename that is safe to create on disk: no folder part, no characters Windows refuses."""
    # The name stays as close as it can, because Backlog finds inline images by filename, so a copied comment shows its
    # images only if their names survive.
    filename_text = str(filename or "")
    path_parts = FOLDER_SEPARATOR_PATTERN.split(filename_text)
    last_part = path_parts[-1]
    replaced_name = UNSAFE_FILENAME_CHARACTERS.sub(SAFE_REPLACEMENT, last_part)
    safe_name = replaced_name.strip(FILENAME_END_CHARACTERS)
    safe_filename_length = config.SERVER_CONFIG.get_safe_filename_length()
    return safe_name[:safe_filename_length] or FALLBACK_FILENAME


def guess_mime_type(filename: str) -> str:
    """Returns a file's MIME type, guessed from its extension, or the default type when the extension is unknown."""
    # The types file_type_config.json lists come first: the Windows registry, which mimetypes reads, misses or
    # mislabels them.
    file_types = config.FILE_TYPE_CONFIG
    filename_parts = os.path.splitext(filename)
    extension = filename_parts[1].lower()
    known_types = file_types.get_mime_types_by_extension()
    if extension in known_types:
        return known_types[extension]
    guessed_type = mimetypes.guess_type(filename)
    mime_type = guessed_type[0]
    if mime_type:
        return mime_type
    return file_types.get_default_mime_type()


def read_bare_mime_type(content_type: str) -> str:
    """Returns the MIME type of a Content-Type header, without its parameters."""
    content_type_text = content_type or ""
    content_type_parts = content_type_text.split(CONTENT_TYPE_PARAMETER_SEPARATOR)
    mime_type = content_type_parts[0]
    return mime_type.strip()


def write_stream(filename: str, chunks: Iterable[bytes], mime_type: str = "", origin: Optional[dict] = None) -> StashEntry:
    """Writes the bytes into the stash as a new file, and returns its entry; a file or stash too large raises an error."""
    safe_filename = make_safe_filename(filename)
    handle = _make_handle()
    stash_folder = make_stash_folder()
    slot_folder = os.path.join(stash_folder, handle)
    os.makedirs(slot_folder, exist_ok=True)
    path = os.path.join(slot_folder, safe_filename)
    try:
        size_bytes = _write_chunks(path, safe_filename, chunks)
        with _lock:
            _check_stash_room(size_bytes)
            stash_mime_type = _choose_mime_type(mime_type, safe_filename)
            stash_entry = _make_entry(handle, safe_filename, path, stash_mime_type, size_bytes, origin or {})
            _entries[handle] = stash_entry
        return stash_entry
    except BaseException:
        # Whatever stopped the write, even a cancelled call, the half-written file goes.
        shutil.rmtree(slot_folder, ignore_errors=True)
        raise


def put_bytes(filename: str, data: bytes, mime_type: str = "", origin: Optional[dict] = None) -> StashEntry:
    """Writes bytes held in memory into the stash as a new file, and returns its entry."""
    chunks = [data]
    return write_stream(filename, chunks, mime_type, origin)


def put_file(path: str, filename: str = "", origin: Optional[dict] = None) -> StashEntry:
    """Copies a local file from an upload folder into the stash, and returns its entry."""
    real_path = resolve_local_path(path)
    if not filename:
        filename = os.path.basename(real_path)
    if not origin:
        origin = {PATH_KEY: real_path}
    chunks = _read_file_chunks(real_path)
    return write_stream(filename, chunks, "", origin)


def get(handle: str) -> StashEntry:
    """Returns the entry of a handle; an unknown handle raises an error that says how to get the file again."""
    handle_text = str(handle)
    stripped_handle = handle_text.strip()
    with _lock:
        stash_entry = _entries.get(stripped_handle)
    if stash_entry is None:
        raise Error(UNKNOWN_HANDLE, f"{handle!r}")
    path = stash_entry.get_path()
    if not os.path.isfile(path):
        raise Error(UNKNOWN_HANDLE, f"{handle!r}")
    return stash_entry


def list_entries() -> list[StashEntry]:
    """Returns every stashed file, in the order it was added."""
    with _lock:
        stash_entries = _entries.values()
        return list(stash_entries)


def remove(handle: str) -> StashEntry:
    """Deletes one stashed file, forgets its handle, and returns its entry."""
    stash_entry = get(handle)
    entry_handle = stash_entry.get_handle()
    with _lock:
        _entries.pop(entry_handle, None)
    path = stash_entry.get_path()
    slot_folder = os.path.dirname(path)
    shutil.rmtree(slot_folder, ignore_errors=True)
    return stash_entry


def clear() -> int:
    """Deletes every stashed file and this run's stash folder, and returns how many files there were."""
    with _lock:
        removed_count = len(_entries)
        _entries.clear()
    shutil.rmtree(_STASH_FOLDER, ignore_errors=True)
    return removed_count


def list_allowed_folders() -> list[str]:
    """Returns the folders local files may come from: the upload folders, then this run's stash folder."""
    allowed_folders = list(config.UPLOAD_FOLDERS)
    allowed_folders.append(_STASH_FOLDER)
    return allowed_folders


def is_inside(path: str, folder: str) -> bool:
    """Whether the path is the folder or lies below it, once links and '..' are resolved."""
    real_path = os.path.realpath(path)
    real_folder = os.path.realpath(folder)
    normal_path = os.path.normcase(real_path)
    normal_folder = os.path.normcase(real_folder)
    try:
        common_path = os.path.commonpath([normal_path, normal_folder])
    except ValueError:
        # Paths on different Windows drives are never inside each other.
        return False
    return common_path == normal_folder


def resolve_local_path(path: str) -> str:
    """Returns the real path of an existing file in an allowed folder; any other path raises an error."""
    # The path is resolved first, links and '..' included, so it cannot leave an allowed folder by a detour.
    path_text = str(path)
    stripped_path = path_text.strip()
    unquoted_path = stripped_path.strip(PATH_QUOTE)
    expanded_path = os.path.expanduser(unquoted_path)
    real_path = os.path.realpath(expanded_path)
    allowed_folders = list_allowed_folders()
    is_allowed = False
    for folder in allowed_folders:
        if is_inside(real_path, folder):
            is_allowed = True
    if not is_allowed:
        folder_list = FOLDER_LIST_SEPARATOR.join(allowed_folders)
        raise Error(OUTSIDE_UPLOAD_FOLDERS, f"{path!r}", f"allowed: {folder_list}")
    if not os.path.isfile(real_path):
        raise Error(NO_SUCH_FILE, f"{path!r}")
    return real_path


def make_local_entry(path: str) -> StashEntry:
    """Returns an entry for a local file in an allowed folder, without copying it into the stash."""
    real_path = resolve_local_path(path)
    filename = os.path.basename(real_path)
    mime_type = guess_mime_type(filename)
    size_bytes = os.path.getsize(real_path)
    origin = {PATH_KEY: real_path}
    return _make_entry("", filename, real_path, mime_type, size_bytes, origin)


def sweep_stale() -> None:
    """Deletes the stash folders of earlier runs that were killed before they could clean up."""
    # The folders are named by process id, and other servers (Claude Desktop and Claude Code side by side) may be
    # running, so only folders idle for stash_stale_hours go.
    if not os.path.isdir(config.TEMP_FOLDER):
        return
    stale_seconds = config.SERVER_CONFIG.get_stash_stale_hours() * SECONDS_PER_HOUR
    now = time.time()
    cutoff_time = now - stale_seconds
    folder_names = os.listdir(config.TEMP_FOLDER)
    for folder_name in folder_names:
        folder = os.path.join(config.TEMP_FOLDER, folder_name)
        if folder == _STASH_FOLDER or not os.path.isdir(folder):
            continue
        try:
            last_change_time = _read_last_change_time(folder)
        except OSError:
            # The folder went or cannot be read; the next start tries again.
            continue
        if last_change_time < cutoff_time:
            shutil.rmtree(folder, ignore_errors=True)


def _make_handle() -> str:
    """Returns a handle no other file of this run has."""
    with _lock:
        handle_number = next(_handle_numbers)
    return f"{HANDLE_PREFIX}{handle_number}"


def _write_chunks(path: str, filename: str, chunks: Iterable[bytes]) -> int:
    """Writes the bytes to the path, and returns how many there were; a file too large stops partway with an error."""
    # The limit is checked while writing, so a download too large stops partway instead of filling the disk first.
    max_file_bytes = read_max_file_bytes()
    size_bytes = 0
    with open(path, WRITE_BYTES_MODE) as file:
        for chunk in chunks:
            if not chunk:
                continue
            size_bytes = size_bytes + len(chunk)
            if size_bytes > max_file_bytes:
                raise Error(FILE_TOO_LARGE, f"{filename!r}", f"{config.MAX_FILE_MEGABYTES:g} MB")
            file.write(chunk)
    return size_bytes


def _check_stash_room(size_bytes: int) -> None:
    """Raises an error when a new file of this size would make the stash hold more than its limit; hold _lock."""
    stash_bytes = 0
    for handle in _entries:
        stash_entry = _entries[handle]
        stash_bytes = stash_bytes + stash_entry.get_size_bytes()
    stash_max_bytes = config.STASH_MAX_MEGABYTES * BYTES_PER_MEGABYTE
    if stash_bytes + size_bytes > stash_max_bytes:
        raise Error(STASH_FULL, f"{config.STASH_MAX_MEGABYTES:g} MB")


def _choose_mime_type(mime_type: str, filename: str) -> str:
    """Returns the MIME type given, without its parameters, or one guessed from the filename when it says nothing."""
    bare_mime_type = read_bare_mime_type(mime_type)
    default_mime_type = config.FILE_TYPE_CONFIG.get_default_mime_type()
    if not bare_mime_type or bare_mime_type == default_mime_type:
        return guess_mime_type(filename)
    return bare_mime_type


def _make_entry(handle: str, filename: str, path: str, mime_type: str, size_bytes: int, origin: dict) -> StashEntry:
    """Returns a stash entry with the given fields."""
    stash_entry = StashEntry()
    stash_entry.set_handle(handle)
    stash_entry.set_filename(filename)
    stash_entry.set_path(path)
    stash_entry.set_mime_type(mime_type)
    stash_entry.set_size_bytes(size_bytes)
    stash_entry.set_origin(origin)
    return stash_entry


def _read_file_chunks(path: str) -> Iterator[bytes]:
    """Yields a file's bytes a piece at a time."""
    chunk_bytes = config.SERVER_CONFIG.get_download_chunk_bytes()
    with open(path, READ_BYTES_MODE) as file:
        while True:
            chunk = file.read(chunk_bytes)
            if not chunk:
                return
            yield chunk


def _read_last_change_time(folder: str) -> float:
    """Returns the newest change time, in seconds since the epoch, of a folder or any file below it."""
    last_change_time = os.path.getmtime(folder)
    folder_walk = os.walk(folder)
    for walk_step in folder_walk:
        walk_folder = walk_step[0]
        filenames = walk_step[2]
        for filename in filenames:
            path = os.path.join(walk_folder, filename)
            try:
                change_time = os.path.getmtime(path)
            except OSError:
                # A file deleted or locked during the walk no longer counts as a change.
                continue
            last_change_time = max(last_change_time, change_time)
    return last_change_time


#===------------------------------------------------------------------------===#
# Values worked out at import
#===------------------------------------------------------------------------===#

_process_id = os.getpid()
_process_folder_name = str(_process_id)
# This run's stash folder: a folder named for the process, in the temp folder.
_STASH_FOLDER = os.path.join(config.TEMP_FOLDER, _process_folder_name)
# Held by every read or change of _entries and _handle_numbers, which worker threads share.
_lock = threading.Lock()
# The stashed files, by handle.
_entries: dict[str, StashEntry] = {}
# The numbers the handles are made from.
_handle_numbers = itertools.count(1)
# The stash folder goes when the server exits.
atexit.register(shutil.rmtree, _STASH_FOLDER, ignore_errors=True)
