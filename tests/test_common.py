"""Tests for issue-key validation and normalisation (backlog_mcp.common)."""

import unittest

from backlog_mcp.common import check_issue_key, normalize_keys
from backlog_mcp.structures.error import Error


class CheckIssueKeyTest(unittest.TestCase):
    """check_issue_key accepts keys and ids, and refuses anything that could alter a URL path."""

    def test_accepts_keys_and_numeric_ids(self):
        self.assertEqual(check_issue_key("PROJ-1"), "PROJ-1")
        self.assertEqual(check_issue_key(" proj_2-30 "), "PROJ_2-30")
        self.assertEqual(check_issue_key("12345"), "12345")
        self.assertEqual(check_issue_key(678), "678")

    def test_rejects_path_and_query_tricks(self):
        for bad in ["ABC-1/../../projects/ABC", "ABC-1?apiKey=x", "ABC-1#x", "../x",
                    "ABC", "-1", "ABC-", "1ABC-1", "ABC-1\n/x", "ABC-1 2", ""]:
            with self.subTest(value=bad):
                with self.assertRaises(Error):
                    check_issue_key(bad)


class NormalizeKeysTest(unittest.TestCase):
    """normalize_keys validates, deduplicates and refuses oversized lists."""

    def test_none_and_single_string(self):
        self.assertEqual(normalize_keys(None), [])
        self.assertEqual(normalize_keys("a-1"), ["A-1"])

    def test_drops_blanks_and_duplicates_keeping_order(self):
        self.assertEqual(normalize_keys(["B-2", "a-1", " ", "A-1", "B-2"]), ["B-2", "A-1"])

    def test_limit_is_inclusive(self):
        self.assertEqual(len(normalize_keys([f"A-{i}" for i in range(50)])), 50)

    def test_over_limit_raises_instead_of_truncating(self):
        with self.assertRaises(Error):
            normalize_keys([f"A-{i}" for i in range(51)])

    def test_duplicates_do_not_count_towards_limit(self):
        self.assertEqual(normalize_keys(["A-1"] * 60), ["A-1"])

    def test_invalid_key_raises(self):
        with self.assertRaises(Error):
            normalize_keys(["A-1", "A-1/../x"])


if __name__ == "__main__":
    unittest.main()
