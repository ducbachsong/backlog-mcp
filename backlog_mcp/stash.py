"""The file stash: a per-run temp folder that holds files between tool calls.

Files downloaded from Backlog, fetched from a URL, or written by the model are
kept here under short handles ('f1', 'f2', ...). Tools hand each other handles,
not bytes, so an attachment copied from one ticket to another never passes
through the model's context — the upload path reads it straight from disk.

Lifetime: the folder belongs to this server process and is deleted when the
process exits. Folders left behind by a run that was killed are swept at
startup once nothing in them has changed for stash_stale_hours
(configs/server_config.json).

Local paths: `resolve_local_path` is the only way a caller-supplied path reaches
the disk, and it refuses anything outside config.UPLOAD_DIRS + the stash folder.
The model can be steered by ticket text, so it must not be able to read and
upload arbitrary files from the user's machine.
"""

import atexit
import itertools
import mimetypes
import os
import re
import shutil
import threading
import time
from typing import Optional

from . import config
from .structures.error import (
    FILE_TOO_LARGE, NO_SUCH_FILE, OUTSIDE_UPLOAD_FOLDERS, STASH_FULL, UNKNOWN_HANDLE, Error,
)
from .structures.stash_entry import StashEntry


# Bytes in a megabyte, to turn the limits given in megabytes into bytes.
BYTES_PER_MEGABYTE = 1024 * 1024
# Seconds in an hour, to turn stash_stale_hours into seconds.
SECONDS_PER_HOUR = 3600
HANDLE_RE = re.compile(r"^f\d+$")

_ROOT = os.path.join(config.TEMP_ROOT, str(os.getpid()))
_lock = threading.Lock()
_entries: dict[str, StashEntry] = {}
_counter = itertools.count(1)


def root() -> str:
    """Return this run's stash folder, creating it on first use."""
    os.makedirs(_ROOT, exist_ok=True)
    return _ROOT


def max_file_bytes() -> int:
    """The per-file size cap (BACKLOG_MCP_MAX_FILE_MB) in bytes."""
    return int(config.MAX_FILE_MB * BYTES_PER_MEGABYTE)


def safe_name(name: str) -> str:
    """Reduce a caller- or server-supplied filename to one safe to create on disk.

    Keeps the name recognisable — Backlog references inline images by filename,
    so a copied comment only renders if the name survives — but strips any
    directory part and characters Windows refuses.
    """
    base = re.split(r"[\\/]", str(name or ""))[-1]
    base = re.sub(r'[<>:"|?*\x00-\x1f]', "_", base).strip(" .")
    return base[:config.SERVER_CONFIG.get_safe_filename_length()] or "file"


def guess_mime(name: str) -> str:
    """Guess a MIME type from a filename's extension.

    The types configs/file_type_config.json lists come first, because the
    Windows registry, which mimetypes consults, misses or mislabels them.

    Input:
        name: Filename or path.
    Output:
        The MIME type, e.g. 'image/png', or the default type when the
        extension is unknown.
    """
    file_types = config.FILE_TYPE_CONFIG
    ext = os.path.splitext(name)[1].lower()
    known_types = file_types.get_mime_types_by_extension()
    return known_types.get(ext) or mimetypes.guess_type(name)[0] or file_types.get_default_mime_type()


def is_text(mime: str) -> bool:
    """Whether a MIME type is shown as text rather than as bytes."""
    return config.FILE_TYPE_CONFIG.is_text_mime_type(mime)


def _total_bytes() -> int:
    """Total size of all stashed files. Call with _lock held."""
    return sum(e.get_size_bytes() for e in _entries.values())


def write_stream(name: str, chunks, mime: str = "", origin: Optional[dict] = None) -> StashEntry:
    """Write an iterable of byte chunks into the stash as a new entry.

    The size cap is enforced while writing, so an oversized download is
    abandoned part-way instead of filling the disk first.

    Input:
        name: Original filename; sanitised but otherwise kept.
        chunks: Iterable of bytes.
        mime: MIME type; guessed from the name when blank.
        origin: Where the file came from, e.g. {'source', 'issueKey', 'attachmentId'}.
    Output:
        The new StashEntry.
    Raises:
        Error when the file exceeds BACKLOG_MCP_MAX_FILE_MB or the stash
        would exceed BACKLOG_MCP_STASH_MAX_MB.
    """
    name = safe_name(name)
    with _lock:
        handle = f"f{next(_counter)}"
    slot = os.path.join(root(), handle)
    os.makedirs(slot, exist_ok=True)
    path = os.path.join(slot, name)

    cap, size = max_file_bytes(), 0
    try:
        with open(path, "wb") as fh:
            for chunk in chunks:
                if not chunk:
                    continue
                size += len(chunk)
                if size > cap:
                    raise Error(FILE_TOO_LARGE, repr(name), f"{config.MAX_FILE_MB:g} MB")
                fh.write(chunk)
        with _lock:
            if _total_bytes() + size > config.STASH_MAX_MB * BYTES_PER_MEGABYTE:
                raise Error(STASH_FULL, f"{config.STASH_MAX_MB:g} MB")
            mime = (mime or "").split(";")[0].strip()
            if not mime or mime == config.FILE_TYPE_CONFIG.get_default_mime_type():
                mime = guess_mime(name)
            entry = _make_entry(handle, name, path, mime, size, origin or {})
            _entries[handle] = entry
        return entry
    except BaseException:
        shutil.rmtree(slot, ignore_errors=True)
        raise


def put_bytes(name: str, data: bytes, mime: str = "", origin: Optional[dict] = None) -> StashEntry:
    """Stash an in-memory blob. See write_stream."""
    return write_stream(name, [data], mime, origin)


def put_file(path: str, name: str = "", origin: Optional[dict] = None) -> StashEntry:
    """Copy an allowlisted local file into the stash. See resolve_local_path."""
    real = resolve_local_path(path)

    def chunks():
        with open(real, "rb") as fh:
            while chunk := fh.read(config.SERVER_CONFIG.get_download_chunk_bytes()):
                yield chunk

    return write_stream(name or os.path.basename(real), chunks(), "",
                        origin or {"path": real})


def get(handle: str) -> StashEntry:
    """Look up a handle.

    Raises:
        Error with a message that tells the model how to recover — handles
        do not survive a server restart, so 'not found' usually means re-fetch.
    """
    with _lock:
        entry = _entries.get(str(handle).strip())
    if not entry or not os.path.isfile(entry.get_path()):
        raise Error(UNKNOWN_HANDLE, repr(handle))
    return entry


def entries() -> list[StashEntry]:
    """Every stashed file, in the order it was added."""
    with _lock:
        return list(_entries.values())


def remove(handle: str) -> StashEntry:
    """Delete one stashed file and forget its handle.

    Input:  handle: Stash handle, e.g. 'f1'.
    Output: The removed StashEntry.
    Raises: Error when the handle is unknown (see get).
    """
    entry = get(handle)
    with _lock:
        _entries.pop(entry.get_handle(), None)
    shutil.rmtree(os.path.dirname(entry.get_path()), ignore_errors=True)
    return entry


def clear() -> int:
    """Delete every stashed file and this run's stash folder.

    Output: How many entries were removed.
    """
    with _lock:
        n = len(_entries)
        _entries.clear()
    shutil.rmtree(_ROOT, ignore_errors=True)
    return n


# ── Local paths ──────────────────────────────────────────────────────────────

def allowed_dirs() -> list[str]:
    """Folders local paths may come from: config.UPLOAD_DIRS plus this run's stash."""
    return list(config.UPLOAD_DIRS) + [_ROOT]


def inside(path: str, folder: str) -> bool:
    """Whether `path` is `folder` or lies below it, after resolving links and '..'.

    Paths on different Windows drives are never inside each other.
    """
    p = os.path.normcase(os.path.realpath(path))
    f = os.path.normcase(os.path.realpath(folder))
    try:
        return os.path.commonpath([p, f]) == f
    except ValueError:  # different drives on Windows
        return False


def resolve_local_path(path: str) -> str:
    """Check a caller-supplied path against the upload allowlist.

    The path is fully resolved first (symlinks, '..') so it cannot escape an
    allowed folder by indirection.

    Input:
        path: Absolute path, or one starting with '~'.
    Output:
        The resolved real path of an existing file.
    Raises:
        Error when the file does not exist or sits outside every allowed folder.
    """
    real = os.path.realpath(os.path.expanduser(str(path).strip().strip('"')))
    if not any(inside(real, d) for d in allowed_dirs()):
        raise Error(OUTSIDE_UPLOAD_FOLDERS, repr(path), f"allowed: {'; '.join(allowed_dirs())}")
    if not os.path.isfile(real):
        raise Error(NO_SUCH_FILE, repr(path))
    return real


def local_entry(path: str) -> StashEntry:
    """Describe an allowlisted local file as a StashEntry without copying it."""
    real = resolve_local_path(path)
    name = os.path.basename(real)
    return _make_entry("", name, real, guess_mime(name), os.path.getsize(real), {"path": real})


def _make_entry(handle: str, filename: str, path: str, mime_type: str, size_bytes: int, origin: dict) -> StashEntry:
    """Fill a StashEntry field by field."""
    entry = StashEntry()
    entry.set_handle(handle)
    entry.set_filename(filename)
    entry.set_path(path)
    entry.set_mime_type(mime_type)
    entry.set_size_bytes(size_bytes)
    entry.set_origin(origin)
    return entry


# ── Lifetime ─────────────────────────────────────────────────────────────────

def _last_change(folder: str) -> float:
    """Newest modification time (epoch seconds) of a folder or any file below it."""
    latest = os.path.getmtime(folder)
    for dirpath, _dirs, files in os.walk(folder):
        for f in files:
            try:
                latest = max(latest, os.path.getmtime(os.path.join(dirpath, f)))
            except OSError:
                pass  # deleted or locked while walking: it no longer counts as activity
    return latest


def sweep_stale() -> None:
    """Delete stash folders of earlier runs that were killed before cleaning up.

    Folders are keyed by pid, and other server instances (Claude Desktop and
    Claude Code side by side) may be alive, so only folders idle for
    stash_stale_hours are removed.
    """
    if not os.path.isdir(config.TEMP_ROOT):
        return
    cutoff = time.time() - config.SERVER_CONFIG.get_stash_stale_hours() * SECONDS_PER_HOUR
    for name in os.listdir(config.TEMP_ROOT):
        folder = os.path.join(config.TEMP_ROOT, name)
        if folder == _ROOT or not os.path.isdir(folder):
            continue
        try:
            if _last_change(folder) < cutoff:
                shutil.rmtree(folder, ignore_errors=True)
        except OSError:
            pass  # vanished or unreadable folder: best-effort cleanup, retried next start


atexit.register(lambda: shutil.rmtree(_ROOT, ignore_errors=True))
