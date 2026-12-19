"""test_stash.py: checks the stash's upload folders, its filenames and its size limit."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

from backlog_mcp import stash
from backlog_mcp.structures.error import Error

# A size limit of 10 bytes, in megabytes.
TEN_BYTES_IN_MEGABYTES = 10 / stash.BYTES_PER_MEGABYTE
# How the test writes its files.
WRITE_MODE = "w"
ENCODING = "utf-8"


class LocalPathAllowlistTest(unittest.TestCase):
    """resolve_local_path lets through only existing files inside an allowed folder."""

    def setUp(self):
        self.temp_folder = tempfile.mkdtemp()
        self.allowed_folder = os.path.join(self.temp_folder, "allowed")
        os.makedirs(self.allowed_folder)
        self.inside_file = os.path.join(self.allowed_folder, "ok.txt")
        self.outside_file = os.path.join(self.temp_folder, "secret.txt")
        _write_file(self.inside_file)
        _write_file(self.outside_file)
        patcher = mock.patch.object(stash.config, "UPLOAD_FOLDERS", [self.allowed_folder])
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        shutil.rmtree(self.temp_folder, ignore_errors=True)

    def test_file_inside_allowed_folder(self):
        resolved_path = stash.resolve_local_path(self.inside_file)
        real_path = os.path.realpath(self.inside_file)
        resolved_case_path = os.path.normcase(resolved_path)
        real_case_path = os.path.normcase(real_path)
        self.assertEqual(resolved_case_path, real_case_path)

    def test_file_outside_is_refused(self):
        with self.assertRaises(Error):
            stash.resolve_local_path(self.outside_file)

    def test_dot_dot_cannot_escape(self):
        escaping_path = os.path.join(self.allowed_folder, "..", "secret.txt")
        with self.assertRaises(Error):
            stash.resolve_local_path(escaping_path)

    def test_sibling_folder_with_shared_prefix_is_refused(self):
        sibling_folder = self.allowed_folder + "-evil"
        os.makedirs(sibling_folder)
        sibling_file = os.path.join(sibling_folder, "x.txt")
        _write_file(sibling_file)
        with self.assertRaises(Error):
            stash.resolve_local_path(sibling_file)

    def test_missing_file_is_refused(self):
        missing_file = os.path.join(self.allowed_folder, "nope.txt")
        with self.assertRaises(Error):
            stash.resolve_local_path(missing_file)


class SafeFilenameTest(unittest.TestCase):
    """make_safe_filename strips folders and the characters Windows refuses."""

    def test_strips_folders_and_bad_characters(self):
        filename_without_folders = stash.make_safe_filename("../../etc/passwd")
        filename_without_bad_characters = stash.make_safe_filename(r"C:\x\a<b>.png")
        filename_for_nothing = stash.make_safe_filename("")
        self.assertEqual(filename_without_folders, "passwd")
        self.assertEqual(filename_without_bad_characters, "a_b_.png")
        self.assertEqual(filename_for_nothing, "file")

    def test_bare_mime_type(self):
        bare_mime_type = stash.read_bare_mime_type("text/plain; charset=utf-8")
        missing_mime_type = stash.read_bare_mime_type(None)
        self.assertEqual(bare_mime_type, "text/plain")
        self.assertEqual(missing_mime_type, "")


class WriteStreamTest(unittest.TestCase):
    """write_stream holds to the file size limit while writing, and leaves nothing behind."""

    def tearDown(self):
        stash.clear()

    def test_stores_and_returns_handle(self):
        stash_entry = stash.put_bytes("note.md", b"hello")
        handle = stash_entry.get_handle()
        size_bytes = stash_entry.get_size_bytes()
        mime_type = stash_entry.get_mime_type()
        found_stash_entry = stash.get(handle)
        self.assertRegex(handle, r"^f\d+$")
        self.assertEqual(size_bytes, 5)
        self.assertEqual(mime_type, "text/markdown")
        self.assertIs(found_stash_entry, stash_entry)

    def test_oversized_file_is_abandoned(self):
        with mock.patch.object(stash.config, "MAX_FILE_MEGABYTES", TEN_BYTES_IN_MEGABYTES):
            with self.assertRaises(Error):
                stash.write_stream("big.bin", [b"123456", b"789012"])
        stash_entries = stash.list_entries()
        self.assertEqual(stash_entries, [])


def _write_file(path: str) -> None:
    """Writes a file of one character at the path."""
    with open(path, WRITE_MODE, encoding=ENCODING) as file:
        file.write("x")


if __name__ == "__main__":
    unittest.main()
