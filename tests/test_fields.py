"""Tests for field resolution, filters and mentions (backlog_mcp.fields, backlog_mcp.api.meta)."""

import importlib
import threading
import time
import unittest
from unittest import mock

from backlog_mcp import api, fields
from backlog_mcp.structures.error import Error

meta = importlib.import_module("backlog_mcp.api.meta")

_USERS = [{"id": 1, "name": "Tanaka Ichiro"}, {"id": 2, "name": "Tanaka Jiro"},
          {"id": 3, "name": "Sato"}]


class ResolveFieldIdTest(unittest.TestCase):
    """resolve_field_id picks exactly one option or explains why it cannot."""

    def setUp(self):
        patcher = mock.patch.object(meta, "read_metadata", lambda source, kind: _USERS)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_numeric_value_is_an_id(self):
        self.assertEqual(meta.find_field_id("", "assignee", "42"), 42)

    def test_exact_then_unique_substring(self):
        self.assertEqual(meta.find_field_id("", "assignee", "tanaka ichiro"), 1)
        self.assertEqual(meta.find_field_id("", "assignee", "jiro"), 2)

    def test_ambiguous_substring_is_an_error(self):
        with self.assertRaisesRegex(Error, "several"):
            meta.find_field_id("", "assignee", "tanaka")

    def test_no_match_lists_options(self):
        with self.assertRaisesRegex(Error, "Sato"):
            meta.find_field_id("", "assignee", "nobody")


class MetaCacheTest(unittest.TestCase):
    """The metadata cache fetches each key once, even under concurrent misses."""

    def test_concurrent_misses_fetch_once(self):
        calls = []

        def slow_get(source, endpoint):
            calls.append(endpoint)
            time.sleep(0.05)
            return _USERS

        meta.clear_metadata_cache()
        self.addCleanup(meta.clear_metadata_cache)
        with mock.patch.object(meta, "get", slow_get), \
                mock.patch.object(meta, "read_project_key", lambda source: "P"):
            threads = [threading.Thread(target=meta.read_metadata, args=("", "users")) for _ in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(len(calls), 1)


class IssueFilterIdsTest(unittest.TestCase):
    """Status filters are case-insensitive and unknown names are errors, not 'no filter'."""

    def setUp(self):
        for name in ("find_user_ids", "find_option_ids"):
            patcher = mock.patch.object(api, name, lambda *args: None)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _status_ids(self, status):
        issue_filter = fields.make_issue_filter("", status, "", "", "", "", "", "")
        return issue_filter.get_status_ids()

    def test_status_names(self):
        self.assertEqual(self._status_ids("Open, in_progress"), [1, 2])
        self.assertIsNone(self._status_ids("all"))
        self.assertIsNone(self._status_ids(""))

    def test_unknown_status_raises(self):
        with self.assertRaises(Error):
            self._status_ids("opne")


class BuildIssueFieldsTest(unittest.TestCase):
    """build_issue_fields sends only what was given; 0 hours is a real value."""

    def test_hours(self):
        self.assertEqual(fields.build_issue_fields("", {}), {})
        self.assertEqual(fields.build_issue_fields("", {"actual_hours": None, "summary": ""}), {})
        self.assertEqual(fields.build_issue_fields("", {"actual_hours": 0.0}), {"actualHours": 0.0})

    def test_zero_parent_id_is_left_alone(self):
        self.assertEqual(fields.build_issue_fields("", {"parent_issue_id": 0}), {})
        self.assertEqual(fields.build_issue_fields("", {"parent_issue_id": 12}), {"parentIssueId": 12})

    def test_clear_fields(self):
        self.assertEqual(fields.build_issue_fields("", {}, "assignee, category"),
                         {"assigneeId": "", "categoryId[]": [""]})
        with self.assertRaises(Error):
            fields.build_issue_fields("", {}, "summary")


class ApplyMentionsTest(unittest.TestCase):
    """apply_mentions turns '@Name' into a real mention or prepends the token."""

    def setUp(self):
        patcher = mock.patch.object(api, "read_metadata", lambda source, kind: _USERS)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_replaces_or_prepends(self):
        result = fields.apply_mentions("", "thanks @Sato", [3, 1])
        self.assertEqual(result.get_body(), "<@U1>\nthanks <@U3>")
        self.assertEqual(result.get_user_ids(), [3, 1])

    def test_no_mentions(self):
        result = fields.apply_mentions("", "hi", None)
        self.assertEqual((result.get_body(), result.get_user_ids()), ("hi", []))

    def test_unknown_user_lists_the_members(self):
        with self.assertRaisesRegex(Error, "Tanaka Ichiro.*Tanaka Jiro.*Sato"):
            fields.apply_mentions("", "hi", [99])


if __name__ == "__main__":
    unittest.main()
