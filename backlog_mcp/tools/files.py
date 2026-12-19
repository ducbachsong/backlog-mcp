"""Tool: the local file stash — files kept between tool calls for later upload.

Anything that should end up attached in Backlog but does not come from Backlog
lands here: a file the user saved to Downloads, something found on the web, or
content the model wrote itself. See ..stash for lifetime and the path allowlist.
"""

import base64
import binascii
import ipaddress
import mimetypes
import os
import re
import socket
from datetime import datetime
from typing import Literal
from urllib.parse import unquote, urljoin, urlparse

import requests

from ..app import mcp
from ..batch import batch_in_order
from .. import config, stash
from ..api import scrub_secrets
from ..structures.error import (
    DOWNLOAD_FAILED, NOT_A_FOLDER, NOT_A_WEB_URL, NOT_AN_UPLOAD_FOLDER, NOT_BASE64, NOT_PUBLIC_ADDRESS,
    OUTSIDE_UPLOAD_FOLDERS, PASS_ONE_OF, REQUIRED, TOO_MANY_REDIRECTS, UNKNOWN_HOST, UNKNOWN_VALUE, Error,
)
from ..structures.stash_entry import StashEntry
from .attachments import decode_attachment


# Bytes in a megabyte, to compare a file's size with a limit given in megabytes.
_BYTES_PER_MEGABYTE = 1024 * 1024


def _check_public_url(url: str) -> None:
    """Refuse non-http(s) URLs and hosts that resolve to private addresses.

    Ticket text can steer the model, so a URL fetch must not become a way to
    pull intranet or cloud-metadata content into a Backlog attachment.
    """
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise Error(NOT_A_WEB_URL, scrub_secrets(url))
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except socket.gaierror as e:
        raise Error(UNKNOWN_HOST, repr(p.hostname), e) from None
    for info in infos:
        addr = ipaddress.ip_address(info[4][0].split("%")[0])
        if not addr.is_global:
            raise Error(NOT_PUBLIC_ADDRESS, repr(p.hostname), addr)


def _filename_from(r: requests.Response, url: str) -> str:
    """Pick a download's filename: Content-Disposition first, then the URL path.

    Output: The decoded filename, or 'download' when neither gives one.
    """
    cd = r.headers.get("Content-Disposition") or ""
    m = re.search(r"filename\*=(?:UTF-8'')?([^;]+)", cd, re.I) or re.search(r'filename="?([^";]+)', cd, re.I)
    if m:
        return unquote(m.group(1).strip())
    return unquote(os.path.basename(urlparse(url).path)) or "download"


def _fetch_url(url: str, filename: str) -> StashEntry:
    """Download a public URL into the stash, re-checking every redirect hop."""
    settings = config.SERVER_CONFIG
    for _ in range(settings.get_max_redirects()):
        _check_public_url(url)
        try:
            r = requests.get(url, stream=True, timeout=settings.get_request_timeout_seconds(), allow_redirects=False,
                             headers={"User-Agent": settings.get_user_agent()})
        except requests.exceptions.RequestException as e:
            raise Error(DOWNLOAD_FAILED, scrub_secrets(e)) from None
        if r.is_redirect:
            url = urljoin(url, r.headers.get("Location", ""))
            r.close()
            continue
        try:
            if r.status_code >= 400:
                raise Error(DOWNLOAD_FAILED, f"HTTP {r.status_code}", scrub_secrets(url))
            mime = (r.headers.get("Content-Type") or "").split(";")[0].strip()
            name = filename or _filename_from(r, url)
            if "." not in name and mime:
                name += mimetypes.guess_extension(mime) or ""
            try:
                return stash.write_stream(name, r.iter_content(settings.get_download_chunk_bytes()), mime,
                                          {"url": scrub_secrets(url)})
            except requests.exceptions.RequestException as e:
                raise Error(DOWNLOAD_FAILED, scrub_secrets(e)) from None
        finally:
            r.close()
    raise Error(TOO_MANY_REDIRECTS, scrub_secrets(url))


_DIR_ALIASES = {"downloads": "Downloads", "desktop": "Desktop"}


def _list_dir(folder: str, limit: int) -> dict:
    """List the newest files of an allowlisted folder (manage_files list_dir).

    Input:
        folder: 'stash' or '' (this run's stash, recursive), 'downloads' /
                'desktop' (that allowlisted folder, top level only), or a path
                inside the allowlist (top level only).
        limit: Maximum files to return, clamped to 1..200.
    Output:
        {'folder', 'files': [{'path', 'name', 'size', 'modified'}]} newest
        first.
    Raises:
        Error for a folder outside the allowlist, or one that does not exist.
    """
    if folder.lower() == "stash" or not folder:
        path = stash.make_stash_folder()
    elif folder.lower() in _DIR_ALIASES:
        want = _DIR_ALIASES[folder.lower()]
        path = next((d for d in stash.list_allowed_folders() if os.path.basename(d.rstrip("\\/")) == want), "")
        if not path:
            raise Error(NOT_AN_UPLOAD_FOLDER, want, f"allowed: {stash.list_allowed_folders()}")
    else:
        path = os.path.realpath(os.path.expanduser(folder))
        if not any(stash.is_inside(path, d) for d in stash.list_allowed_folders()):
            raise Error(OUTSIDE_UPLOAD_FOLDERS, repr(folder), f"allowed: {stash.list_allowed_folders()}")
    if not os.path.isdir(path):
        raise Error(NOT_A_FOLDER, repr(folder))
    files = []
    for dirpath, _dirs, names in os.walk(path):
        for n in names:
            full = os.path.join(dirpath, n)
            try:
                st = os.stat(full)
            except OSError:
                continue  # deleted or unreadable since os.walk listed it: leave it out
            files.append((st.st_mtime, full, st.st_size))
        if dirpath == path and folder.lower() != "stash":
            break  # top level only for user folders
    files.sort(reverse=True)
    return {"folder": path, "files": [
        {"path": f, "name": os.path.basename(f), "size": size,
         "modified": datetime.fromtimestamp(mt).isoformat(timespec="seconds")}
        for mt, f, size in files[:max(1, min(limit, config.SERVER_CONFIG.get_folder_listing_max_files()))]
    ]}


@mcp.tool()
@batch_in_order
def manage_files(
    action: Literal["list", "add", "view", "remove", "clear", "list_dir"],
    handle: str = "",
    path: str = "",
    url: str = "",
    text: str = "",
    data_base64: str = "",
    filename: str = "",
    folder: str = "",
    limit: int = 20,
):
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
    if action == "list":
        return {"stash_folder": stash.make_stash_folder(),
                "files": [e.make_answer() for e in stash.list_entries()],
                "upload_allowlist": stash.list_allowed_folders()}

    if action == "add":
        given = [k for k, v in (("path", path), ("url", url), ("text", text),
                                ("data_base64", data_base64)) if v]
        if len(given) != 1:
            raise Error(PASS_ONE_OF, "path, url, text, data_base64")
        if path:
            return stash.put_file(path, filename).make_answer()
        if url:
            return _fetch_url(url.strip(), filename).make_answer()
        if not filename:
            raise Error(REQUIRED, "filename", "with text or data_base64")
        if text:
            return stash.put_bytes(filename, text.encode("utf-8"), "",
                                   {"written_by": "model"}).make_answer()
        try:
            data = base64.b64decode(data_base64, validate=True)
        except (binascii.Error, ValueError):
            raise Error(NOT_BASE64, "data_base64") from None
        return stash.put_bytes(filename, data, "", {"written_by": "model"}).make_answer()

    if action == "view":
        e = stash.get(handle)
        if config.FILE_TYPE_CONFIG.is_text_mime_type(e.get_mime_type()):
            view_length = config.SERVER_CONFIG.get_text_view_length()
            with open(e.get_path(), "rb") as fh:
                body = fh.read(view_length + 1)
            out = {"name": e.get_filename(), "text": body[:view_length].decode("utf-8", errors="replace")}
            if len(body) > view_length:
                out["truncated"] = True
            return out
        image_view_bytes = config.SERVER_CONFIG.get_image_view_megabytes() * _BYTES_PER_MEGABYTE
        if config.FILE_TYPE_CONFIG.is_image_mime_type(e.get_mime_type()) and e.get_size_bytes() <= image_view_bytes:
            with open(e.get_path(), "rb") as fh:
                return decode_attachment(fh.read(), e.get_mime_type())
        return e.make_answer()

    if action == "remove":
        handles = [h.strip() for h in handle.split(",") if h.strip()]
        if not handles:
            raise Error(REQUIRED, "handle", "for action='remove'")
        return {"removed": [stash.remove(h).get_handle() for h in handles]}

    if action == "clear":
        return {"removed": stash.clear()}

    if action == "list_dir":
        return _list_dir(folder.strip(), limit)

    raise Error(UNKNOWN_VALUE, f"action {action!r}", "valid: list, add, view, remove, clear, list_dir")
