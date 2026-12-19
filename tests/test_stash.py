"""Tests for the upload allowlist and the stash size caps (backlog_mcp.stash)."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

from backlog_mcp import stash
from backlog_mcp.structures.error import Error


class LocalPathAllowlistTest(unittest.TestCase):
    """resolve_local_path only lets through existing files inside an allowed folder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.allowed = os.path.join(self.tmp, "allowed")
        os.makedirs(self.allowed)
        self.inside_file = os.path.join(self.allowed, "ok.txt")
        self.outside_file = os.path.join(self.tmp, "secret.txt")
        for path in (self.inside_file, self.outside_file):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("x")
        patcher = mock.patch.object(stash.config, "UPLOAD_FOLDERS", [self.allowed])
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_file_inside_allowed_folder(self):
        self.assertEqual(os.path.normcase(stash.resolve_local_path(self.inside_file)),
                         os.path.normcase(os.path.realpath(self.inside_file)))

    def test_file_outside_is_refused(self):
        with self.assertRaises(Error):
            stash.resolve_local_path(self.outside_file)

    def test_dot_dot_cannot_escape(self):
        with self.assertRaises(Error):
            stash.resolve_local_path(os.path.join(self.allowed, "..", "secret.txt"))

    def test_sibling_folder_with_shared_prefix_is_refused(self):
        sibling = self.allowed + "-evil"
        os.makedirs(sibling)
        path = os.path.join(sibling, "x.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("x")
        with self.assertRaises(Error):
            stash.resolve_local_path(path)

    def test_missing_file_is_refused(self):
        with self.assertRaises(Error):
            stash.resolve_local_path(os.path.join(self.allowed, "nope.txt"))


class SafeNameTest(unittest.TestCase):
    """safe_name strips directories and characters Windows refuses."""

    def test_strips_directories_and_bad_characters(self):
        self.assertEqual(stash.make_safe_filename("../../etc/passwd"), "passwd")
        self.assertEqual(stash.make_safe_filename(r"C:\x\a<b>.png"), "a_b_.png")
        self.assertEqual(stash.make_safe_filename(""), "file")


class WriteStreamTest(unittest.TestCase):
    """write_stream enforces the per-file cap while writing and leaves nothing behind."""

    def tearDown(self):
        stash.clear()

    def test_stores_and_returns_handle(self):
        entry = stash.put_bytes("note.md", b"hello")
        self.assertRegex(entry.get_handle(), r"^f\d+$")
        self.assertEqual((entry.get_size_bytes(), entry.get_mime_type()), (5, "text/markdown"))
        self.assertIs(stash.get(entry.get_handle()), entry)

    def test_oversized_file_is_abandoned(self):
        with mock.patch.object(stash.config, "MAX_FILE_MEGABYTES", 10 / (1024 * 1024)):  # 10 bytes
            with self.assertRaises(Error):
                stash.write_stream("big.bin", [b"123456", b"789012"])
        self.assertEqual(stash.list_entries(), [])


if __name__ == "__main__":
    unittest.main()
