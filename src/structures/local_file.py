"""local_file.py: one file in a local folder, as a folder listing shows it."""

import datetime
import os

from ..json_names import MODIFIED_KEY, NAME_KEY, PATH_KEY, SIZE_KEY

# How precise a listing's change time is.
MODIFIED_TIME_PRECISION = "seconds"


class LocalFile:
    """One file in a local folder: where it is, how big it is, and when it last changed."""

    def __init__(self) -> None:
        """Makes an empty local file, which the folder listing fills with the setters."""
        self._path = ""  # The file's absolute path.
        self._size_bytes = 0  # The file's size, in bytes.
        self._modified_time = 0.0  # When the file last changed, in seconds since the epoch.

    def get_path(self) -> str:
        return self._path

    def set_path(self, path: str) -> None:
        self._path = path

    def get_size_bytes(self) -> int:
        return self._size_bytes

    def set_size_bytes(self, size_bytes: int) -> None:
        self._size_bytes = size_bytes

    def get_modified_time(self) -> float:
        return self._modified_time

    def set_modified_time(self, modified_time: float) -> None:
        self._modified_time = modified_time

    def make_answer(self) -> dict:
        """Returns the file as a folder listing answers with it: its path, name, size and local change time."""
        filename = os.path.basename(self._path)
        modified_datetime = datetime.datetime.fromtimestamp(self._modified_time)
        modified = modified_datetime.isoformat(timespec=MODIFIED_TIME_PRECISION)
        return {PATH_KEY: self._path, NAME_KEY: filename, SIZE_KEY: self._size_bytes, MODIFIED_KEY: modified}
