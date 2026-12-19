"""test_structures.py: checks the structures that do more than hold their fields."""

import os
import unittest

from backlog_mcp.structures.issue_filter import IssueFilter
from backlog_mcp.structures.local_file import LocalFile
from backlog_mcp.structures.stash_entry import StashEntry


class IssueFilterTest(unittest.TestCase):
    """An issue filter sends only the filters that are set, and always the project."""

    def test_empty_filter_sends_only_the_project(self):
        issue_filter = IssueFilter()
        query_parameters = issue_filter.make_query_parameters()
        list_parameters = issue_filter.make_list_parameters(7)
        self.assertEqual(query_parameters, {})
        self.assertEqual(list_parameters, {"projectId[]": [7]})

    def test_set_filters_are_sent(self):
        issue_filter = IssueFilter()
        issue_filter.set_keyword("crash")
        issue_filter.set_due_date_until("2026-12-31")
        issue_filter.set_status_ids([1, 2])
        query_parameters = issue_filter.make_query_parameters()
        list_parameters = issue_filter.make_list_parameters(7)
        self.assertEqual(query_parameters, {"keyword": "crash", "dueDateUntil": "2026-12-31"})
        self.assertEqual(list_parameters, {"projectId[]": [7], "statusId[]": [1, 2]})


class StashEntryTest(unittest.TestCase):
    """A stash entry's answer is a copy, so changing it leaves the entry as it was."""

    def test_answer_copies_the_origin(self):
        stash_entry = StashEntry()
        stash_entry.set_handle("f1")
        stash_entry.set_origin({"url": "https://example.com/a.png"})
        answer = stash_entry.make_answer()
        answer["origin"]["url"] = "changed"
        origin = stash_entry.get_origin()
        self.assertEqual(origin, {"url": "https://example.com/a.png"})


class LocalFileTest(unittest.TestCase):
    """A local file's answer gives its name and its change time to the second."""

    def test_answer(self):
        path = os.path.join("folder", "a.txt")
        local_file = LocalFile()
        local_file.set_path(path)
        local_file.set_size_bytes(3)
        local_file.set_modified_time(0.5)
        answer = local_file.make_answer()
        self.assertEqual(answer["name"], "a.txt")
        self.assertEqual(answer["size"], 3)
        self.assertNotIn(".", answer["modified"])


if __name__ == "__main__":
    unittest.main()
