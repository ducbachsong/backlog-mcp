"""Tests for the `items` batch mode decorator (backlog_mcp.batch)."""

import inspect
import unittest

from backlog_mcp import config
from backlog_mcp.batch import batch_in_order, batch_in_parallel

MAX_ITEMS = config.SERVER_CONFIG.get_max_batch_items()


@batch_in_order
def _repeat(name: str, times: int = 1) -> dict:
    """Test tool: repeat `name` `times` times."""
    if name == "boom":
        raise RuntimeError("failed apiKey=SECRET")
    return {"out": name * times}


@batch_in_parallel
def _repeat_parallel(name: str, times: int = 1) -> dict:
    """Test tool: the same as _repeat, run concurrently."""
    return {"out": name * times}


class BatchTest(unittest.TestCase):
    """@batch keeps single calls working and runs `items` one result per item, in order."""

    def test_single_call_is_unchanged(self):
        self.assertEqual(_repeat(name="a", times=2), {"out": "aa"})

    def test_single_call_missing_required_argument(self):
        self.assertIn("Field required", _repeat()["error"])

    def test_single_call_error_becomes_the_answer(self):
        self.assertNotIn("SECRET", _repeat(name="boom")["error"])

    def test_items_use_top_level_arguments_as_defaults(self):
        result = _repeat(times=3, items=[{"name": "a"}, {"name": "b", "times": 1}])
        self.assertEqual(result["results"], [{"out": "aaa"}, {"out": "b"}])
        self.assertEqual((result["total"], result["failed"]), (2, 0))

    def test_bad_items_fail_alone(self):
        result = _repeat(items=[{"name": "a"}, {"nam": "x"}, {"name": "a", "times": "many"},
                                "not an object", {"name": "boom"}])
        self.assertEqual(result["results"][0], {"out": "a"})
        self.assertIn("unknown argument", result["results"][1]["error"])
        self.assertIn("times", result["results"][2]["error"])
        self.assertIn("error", result["results"][3])
        self.assertNotIn("SECRET", result["results"][4]["error"])
        self.assertEqual(result["failed"], 4)

    def test_too_many_items(self):
        self.assertIn("error", _repeat(items=[{"name": "a"}] * (MAX_ITEMS + 1)))

    def test_parallel_results_keep_input_order(self):
        names = [chr(ord("a") + i) for i in range(20)]
        result = _repeat_parallel(items=[{"name": n} for n in names])
        self.assertEqual([r["out"] for r in result["results"]], names)

    def test_published_signature(self):
        params = inspect.signature(_repeat).parameters
        self.assertIn("items", params)
        self.assertIsNone(params["name"].default)  # required args become optional for items


if __name__ == "__main__":
    unittest.main()
