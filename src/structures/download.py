"""download.py: a file being downloaded from Backlog, read a piece at a time."""

from typing import Iterator


class Download:
    """A file being downloaded from Backlog: its type, and its bytes a piece at a time."""

    def __init__(self) -> None:
        """Makes an empty download, which the HTTP client fills with the setters."""
        self._content_type = ""  # The response's Content-Type header.
        self._chunks = iter(())  # The file's bytes, a piece at a time; reading them may raise a scrubbed error.

    def get_content_type(self) -> str:
        return self._content_type

    def set_content_type(self, content_type: str) -> None:
        self._content_type = content_type

    def get_chunks(self) -> Iterator[bytes]:
        return self._chunks

    def set_chunks(self, chunks: Iterator[bytes]) -> None:
        self._chunks = chunks
