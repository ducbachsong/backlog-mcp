"""stash_entry.py: one file in the stash, or a local file uploaded as it is."""

from ..json_names import HANDLE_KEY, MIME_KEY, NAME_KEY, ORIGIN_KEY, PATH_KEY, SIZE_KEY


class StashEntry:
    """One stashed file, or a local file uploaded without being copied in, whose handle is then empty."""

    def __init__(self) -> None:
        """Makes an empty entry, which the stash fills with the setters."""
        self._handle = ""  # The stash handle; empty for a local file that was not copied in.
        self._filename = ""  # The name Backlog stores the file under, which inline images are matched on.
        self._path = ""  # The file's absolute path on disk.
        self._mime_type = ""  # The file's MIME type.
        self._size_bytes = 0  # The file's size, in bytes.
        self._origin = {}  # Where the file came from: a Backlog attachment, a URL, a local path or the model.

    def get_handle(self) -> str:
        return self._handle

    def set_handle(self, handle: str) -> None:
        self._handle = handle

    def get_filename(self) -> str:
        return self._filename

    def set_filename(self, filename: str) -> None:
        self._filename = filename

    def get_path(self) -> str:
        return self._path

    def set_path(self, path: str) -> None:
        self._path = path

    def get_mime_type(self) -> str:
        return self._mime_type

    def set_mime_type(self, mime_type: str) -> None:
        self._mime_type = mime_type

    def get_size_bytes(self) -> int:
        return self._size_bytes

    def set_size_bytes(self, size_bytes: int) -> None:
        self._size_bytes = size_bytes

    def get_origin(self) -> dict:
        return self._origin

    def set_origin(self, origin: dict) -> None:
        self._origin = origin

    def make_answer(self) -> dict:
        """Returns the entry as the tools answer with it."""
        answer = {
            HANDLE_KEY: self._handle,
            NAME_KEY: self._filename,
            SIZE_KEY: self._size_bytes,
            MIME_KEY: self._mime_type,
            PATH_KEY: self._path,
        }
        # The origin is copied, so a caller that changes the answer cannot change the entry, which worker threads
        # share.
        if self._origin:
            answer[ORIGIN_KEY] = dict(self._origin)
        return answer
