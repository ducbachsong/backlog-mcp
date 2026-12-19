"""test_batch.py: checks batch mode, which gives every tool an `items` argument."""

import inspect
import unittest

from mcp import types as mcp_types

from backlog_mcp import config
from backlog_mcp.batch import batch_in_order, batch_in_parallel
from backlog_mcp.json_names import ERROR_KEY, FAILED_KEY, IMAGE_KEY, RESULTS_KEY, TOTAL_KEY

# The answer key of the test tools.
OUT_KEY = "out"
# The name that makes the test tool fail, with an API key in its message.
FAILING_NAME = "boom"
SECRET = "SECRET"
# The names of the items a parallel run gets, one letter each.
ITEM_NAMES = "abcdefghijklmnopqrst"


@batch_in_order
def _repeat(name: str, times: int = 1) -> dict:
    """A test tool: the name, that many times."""
    if name == FAILING_NAME:
        raise RuntimeError(f"failed apiKey={SECRET}")
    return {OUT_KEY: name * times}


@batch_in_parallel
def _repeat_parallel(name: str, times: int = 1) -> dict:
    """The same test tool, with its items run at once."""
    return {OUT_KEY: name * times}


@batch_in_order
def _show_image(name: str):
    """A test tool that answers with an image block, as get_attachments does."""
    image = mcp_types.ImageContent(type="image", data="AA==", mimeType="image/png")
    return [image]


class BatchTest(unittest.TestCase):
    """Batch mode keeps a direct call as it was, and runs `items` with one result for each item, in order."""

    def test_single_call_is_unchanged(self):
        answer = _repeat(name="a", times=2)
        self.assertEqual(answer, {OUT_KEY: "aa"})

    def test_single_call_missing_required_argument(self):
        answer = _repeat()
        self.assertIn("Field required", answer[ERROR_KEY])

    def test_single_call_error_becomes_the_answer(self):
        answer = _repeat(name=FAILING_NAME)
        self.assertNotIn(SECRET, answer[ERROR_KEY])

    def test_items_use_top_level_arguments_as_defaults(self):
        answer = _repeat(times=3, items=[{"name": "a"}, {"name": "b", "times": 1}])
        self.assertEqual(answer[RESULTS_KEY], [{OUT_KEY: "aaa"}, {OUT_KEY: "b"}])
        self.assertEqual(answer[TOTAL_KEY], 2)
        self.assertEqual(answer[FAILED_KEY], 0)

    def test_bad_items_fail_alone(self):
        items = [{"name": "a"}, {"nam": "x"}, {"name": "a", "times": "many"}, "not an object", {"name": FAILING_NAME}]
        answer = _repeat(items=items)
        results = answer[RESULTS_KEY]
        self.assertEqual(results[0], {OUT_KEY: "a"})
        self.assertIn("unknown argument", results[1][ERROR_KEY])
        self.assertIn("times", results[2][ERROR_KEY])
        self.assertIn(ERROR_KEY, results[3])
        self.assertNotIn(SECRET, results[4][ERROR_KEY])
        self.assertEqual(answer[FAILED_KEY], 4)

    def test_too_many_items(self):
        max_items = config.SERVER_CONFIG.get_max_batch_items()
        items = [{"name": "a"}] * (max_items + 1)
        answer = _repeat(items=items)
        self.assertIn(ERROR_KEY, answer)

    def test_parallel_results_keep_input_order(self):
        names = list(ITEM_NAMES)
        items = []
        for name in names:
            items.append({"name": name})
        answer = _repeat_parallel(items=items)
        outs = []
        for result in answer[RESULTS_KEY]:
            outs.append(result[OUT_KEY])
        self.assertEqual(outs, names)

    def test_images_move_out_of_the_envelope(self):
        answer = _show_image(items=[{"name": "a"}, {"name": "b"}])
        envelope = answer[0]
        self.assertEqual(envelope[RESULTS_KEY], [{IMAGE_KEY: 1}, {IMAGE_KEY: 2}])
        block_count = len(answer)
        self.assertEqual(block_count, 3)

    def test_published_signature(self):
        signature = inspect.signature(_repeat)
        parameters = signature.parameters
        self.assertIn("items", parameters)
        # A required argument becomes optional, because an item may give it instead.
        self.assertIsNone(parameters["name"].default)


if __name__ == "__main__":
    unittest.main()
