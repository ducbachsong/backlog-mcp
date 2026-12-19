"""test_issue_fields.py: checks finding ids by name, the metadata cache, the issue filter, the form and mentions."""

import importlib
import threading
import time
import unittest
from unittest import mock

from backlog_mcp import api, issue_fields
from backlog_mcp.structures.error import Error

metadata = importlib.import_module("backlog_mcp.api.metadata")

# The project members the tests look names up in.
USERS = [{"id": 1, "name": "Tanaka Ichiro"}, {"id": 2, "name": "Tanaka Jiro"}, {"id": 3, "name": "Sato"}]
# The field whose names the tests look up.
ASSIGNEE_FIELD = "assignee"
# The functions a filter test replaces, so no request is sent.
NAME_LOOKUPS = ["find_user_ids", "find_option_ids"]
# How many threads miss the cache at once.
THREAD_COUNT = 10


class FindFieldIdTest(unittest.TestCase):
    """find_field_id finds exactly one option, or says why it cannot."""

    def setUp(self):
        patcher = mock.patch.object(metadata, "read_metadata", _read_users)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_numeric_value_is_an_id(self):
        user_id = metadata.find_field_id("", ASSIGNEE_FIELD, "42")
        self.assertEqual(user_id, 42)

    def test_exact_then_unique_substring(self):
        exact_user_id = metadata.find_field_id("", ASSIGNEE_FIELD, "tanaka ichiro")
        partial_user_id = metadata.find_field_id("", ASSIGNEE_FIELD, "jiro")
        self.assertEqual(exact_user_id, 1)
        self.assertEqual(partial_user_id, 2)

    def test_ambiguous_substring_is_an_error(self):
        with self.assertRaisesRegex(Error, "several"):
            metadata.find_field_id("", ASSIGNEE_FIELD, "tanaka")

    def test_no_match_lists_options(self):
        with self.assertRaisesRegex(Error, "Sato"):
            metadata.find_field_id("", ASSIGNEE_FIELD, "nobody")


class MetadataCacheTest(unittest.TestCase):
    """The metadata cache reads each key once, even when threads miss it together."""

    def test_concurrent_misses_fetch_once(self):
        endpoints_read = []

        def read_slowly(source_name, endpoint):
            endpoints_read.append(endpoint)
            time.sleep(0.05)
            return USERS

        metadata.clear_metadata_cache()
        self.addCleanup(metadata.clear_metadata_cache)
        threads = []
        thread_numbers = range(THREAD_COUNT)
        for thread_number in thread_numbers:
            thread = threading.Thread(target=metadata.read_metadata, args=("", "users"))
            threads.append(thread)
        with mock.patch.object(metadata, "get", read_slowly), mock.patch.object(metadata, "read_project_key", _read_project_key):
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        read_count = len(endpoints_read)
        self.assertEqual(read_count, 1)


class MakeIssueFilterTest(unittest.TestCase):
    """Status names are taken whatever their case, and an unknown one is an error rather than no filter."""

    def setUp(self):
        for lookup_name in NAME_LOOKUPS:
            patcher = mock.patch.object(api, lookup_name, _find_nothing)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_status_names(self):
        named_status_ids = _find_status_ids("Open, in_progress")
        all_status_ids = _find_status_ids("all")
        no_status_ids = _find_status_ids("")
        self.assertEqual(named_status_ids, [1, 2])
        self.assertIsNone(all_status_ids)
        self.assertIsNone(no_status_ids)

    def test_unknown_status_raises(self):
        with self.assertRaises(Error):
            _find_status_ids("opne")


class BuildIssueFieldsTest(unittest.TestCase):
    """build_issue_fields sends only what was given; 0 hours is a real value."""

    def test_hours(self):
        empty_form = issue_fields.build_issue_fields("", {})
        unset_form = issue_fields.build_issue_fields("", {"actual_hours": None, "summary": ""})
        zero_hours_form = issue_fields.build_issue_fields("", {"actual_hours": 0.0})
        self.assertEqual(empty_form, {})
        self.assertEqual(unset_form, {})
        self.assertEqual(zero_hours_form, {"actualHours": 0.0})

    def test_zero_parent_id_is_left_alone(self):
        zero_parent_form = issue_fields.build_issue_fields("", {"parent_issue_id": 0})
        parent_form = issue_fields.build_issue_fields("", {"parent_issue_id": 12})
        self.assertEqual(zero_parent_form, {})
        self.assertEqual(parent_form, {"parentIssueId": 12})

    def test_clear_fields(self):
        form = issue_fields.build_issue_fields("", {}, "assignee, category")
        self.assertEqual(form, {"assigneeId": "", "categoryId[]": [""]})
        with self.assertRaises(Error):
            issue_fields.build_issue_fields("", {}, "summary")


class ApplyMentionsTest(unittest.TestCase):
    """apply_mentions turns '@Name' into a real mention, or puts the token before the body."""

    def setUp(self):
        patcher = mock.patch.object(api, "read_metadata", _read_users)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_replaces_or_prepends(self):
        mentioned_comment = issue_fields.apply_mentions("", "thanks @Sato", [3, 1])
        body = mentioned_comment.get_body()
        user_ids = mentioned_comment.get_user_ids()
        self.assertEqual(body, "<@U1>\nthanks <@U3>")
        self.assertEqual(user_ids, [3, 1])

    def test_no_mentions(self):
        mentioned_comment = issue_fields.apply_mentions("", "hi", None)
        body = mentioned_comment.get_body()
        user_ids = mentioned_comment.get_user_ids()
        self.assertEqual(body, "hi")
        self.assertEqual(user_ids, [])

    def test_unknown_user_lists_the_members(self):
        with self.assertRaisesRegex(Error, "Tanaka Ichiro.*Tanaka Jiro.*Sato"):
            issue_fields.apply_mentions("", "hi", [99])

    def test_notified_names(self):
        notified_names = issue_fields.list_notified_names("", [3, 99])
        no_names = issue_fields.list_notified_names("", [])
        self.assertEqual(notified_names, ["Sato", 99])
        self.assertEqual(no_names, [])


def _read_users(source_name: str, metadata_kind: str) -> list:
    """Stands in for read_metadata: returns the test's project members."""
    return USERS


def _read_project_key(source_name: str) -> str:
    """Stands in for read_project_key."""
    return "P"


def _find_nothing(*arguments) -> None:
    """Stands in for a name lookup that filters nothing."""
    return None


def _find_status_ids(status: str):
    """Returns the status ids of the filter make_issue_filter makes from the status names."""
    issue_filter = issue_fields.make_issue_filter("", status, "", "", "", "", "", "")
    return issue_filter.get_status_ids()


if __name__ == "__main__":
    unittest.main()
