"""test_issue_keys.py: checks the issue key check, which keeps the keys put into URLs to keys."""

import unittest

from backlog_mcp import config
from backlog_mcp.issue_keys import check_issue_key, normalize_keys, require_keys
from backlog_mcp.structures.error import Error

# Values that could change a request's path or query if they went into a URL.
PATH_TRICKS = ["ABC-1/../../projects/ABC", "ABC-1?apiKey=x", "ABC-1#x", "../x", "ABC", "-1", "ABC-", "1ABC-1",
               "ABC-1\n/x", "ABC-1 2", ""]


class CheckIssueKeyTest(unittest.TestCase):
    """check_issue_key takes keys and ids, and refuses anything that could change a URL's path."""

    def test_accepts_keys_and_numeric_ids(self):
        plain_key = check_issue_key("PROJ-1")
        padded_key = check_issue_key(" proj_2-30 ")
        id_text = check_issue_key("12345")
        id_number = check_issue_key(678)
        self.assertEqual(plain_key, "PROJ-1")
        self.assertEqual(padded_key, "PROJ_2-30")
        self.assertEqual(id_text, "12345")
        self.assertEqual(id_number, "678")

    def test_rejects_path_and_query_tricks(self):
        for path_trick in PATH_TRICKS:
            with self.subTest(value=path_trick):
                with self.assertRaises(Error):
                    check_issue_key(path_trick)


class NormalizeKeysTest(unittest.TestCase):
    """normalize_keys checks keys, keeps each once, and refuses lists that are too long."""

    def test_none_and_single_string(self):
        no_keys = normalize_keys(None)
        one_key = normalize_keys("a-1")
        self.assertEqual(no_keys, [])
        self.assertEqual(one_key, ["A-1"])

    def test_drops_blanks_and_duplicates_keeping_order(self):
        issue_keys = normalize_keys(["B-2", "a-1", " ", "A-1", "B-2"])
        self.assertEqual(issue_keys, ["B-2", "A-1"])

    def test_limit_is_inclusive(self):
        max_issue_keys = config.SERVER_CONFIG.get_max_issue_keys()
        given_keys = _make_keys(max_issue_keys)
        issue_keys = normalize_keys(given_keys)
        key_count = len(issue_keys)
        self.assertEqual(key_count, max_issue_keys)

    def test_over_limit_raises_instead_of_truncating(self):
        max_issue_keys = config.SERVER_CONFIG.get_max_issue_keys()
        given_keys = _make_keys(max_issue_keys + 1)
        with self.assertRaises(Error):
            normalize_keys(given_keys)

    def test_duplicates_do_not_count_towards_limit(self):
        max_issue_keys = config.SERVER_CONFIG.get_max_issue_keys()
        given_keys = ["A-1"] * (max_issue_keys + 10)
        issue_keys = normalize_keys(given_keys)
        self.assertEqual(issue_keys, ["A-1"])

    def test_invalid_key_raises(self):
        with self.assertRaises(Error):
            normalize_keys(["A-1", "A-1/../x"])

    def test_required_keys(self):
        issue_keys = require_keys("a-1")
        self.assertEqual(issue_keys, ["A-1"])
        with self.assertRaises(Error):
            require_keys([" "])


def _make_keys(count: int) -> list[str]:
    """Returns that many distinct issue keys."""
    keys = []
    numbers = range(count)
    for number in numbers:
        keys.append(f"A-{number}")
    return keys


if __name__ == "__main__":
    unittest.main()
