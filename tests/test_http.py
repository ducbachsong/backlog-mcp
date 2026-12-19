"""test_http.py: checks the HTTP layer: the endpoint guard, when a request is sent again, and the key scrubbing."""

import importlib
import unittest
from unittest import mock

import requests

from backlog_mcp import api
from backlog_mcp.json_names import FALSE_TEXT, TRUE_TEXT
from backlog_mcp.structures.error import Error
from backlog_mcp.structures.parallel_outcome import ParallelOutcome
from backlog_mcp.structures.source import Source

http = importlib.import_module("backlog_mcp.api.http")
secrets = importlib.import_module("backlog_mcp.api.secrets")

# An API key, and a request URL that holds it.
SECRET_KEY = "SECRETKEY"
URL = f"https://space.backlog.com/api/v2/issues?apiKey={SECRET_KEY}"
# The base URL of the test source.
BASE_URL = "B"
# Endpoints that would reach another path or add query parameters.
BAD_ENDPOINTS = ["/issues/A-1/../../projects/A", "/issues/A-1?x=1", "/issues/A-1#x", "/.."]


class UrlGuardTest(unittest.TestCase):
    """make_url refuses endpoints that would reach another path or add query parameters."""

    def test_plain_endpoint(self):
        source = _make_source(BASE_URL, "")
        url = http.make_url(source, "/issues/A-1")
        self.assertEqual(url, "B/issues/A-1")

    def test_rejects_dot_segments_query_and_fragment(self):
        source = _make_source(BASE_URL, "")
        for bad_endpoint in BAD_ENDPOINTS:
            with self.subTest(endpoint=bad_endpoint):
                with self.assertRaises(Error):
                    http.make_url(source, bad_endpoint)

    def test_allows_dots_inside_a_segment(self):
        source = _make_source(BASE_URL, "")
        url = http.make_url(source, "/files/a..b")
        self.assertEqual(url, "B/files/a..b")


class RetryPolicyTest(unittest.TestCase):
    """_send_request sends a request again only when that cannot make a write happen twice."""

    def setUp(self):
        self.methods_sent = []

    def test_post_read_timeout_is_not_resent(self):
        read_timeout = requests.exceptions.ReadTimeout("t")
        result = self._send("POST", [read_timeout, 201])
        sent_count = len(self.methods_sent)
        self.assertEqual(sent_count, 1)
        self.assertIsInstance(result, requests.exceptions.ReadTimeout)

    def test_post_connection_reset_is_not_resent(self):
        connection_reset = requests.exceptions.ConnectionError("reset")
        result = self._send("POST", [connection_reset, 201])
        sent_count = len(self.methods_sent)
        self.assertEqual(sent_count, 1)
        self.assertIsInstance(result, requests.exceptions.ConnectionError)

    def test_connect_timeout_is_resent_for_any_method(self):
        connect_timeout = requests.exceptions.ConnectTimeout("t")
        result = self._send("PATCH", [connect_timeout, 200])
        sent_count = len(self.methods_sent)
        self.assertEqual(sent_count, 2)
        self.assertEqual(result.status_code, 200)

    def test_get_read_timeout_is_resent(self):
        read_timeout = requests.exceptions.ReadTimeout("t")
        result = self._send("GET", [read_timeout, 200])
        sent_count = len(self.methods_sent)
        self.assertEqual(sent_count, 2)
        self.assertEqual(result.status_code, 200)

    def test_rate_limit_is_resent_then_reported_as_429(self):
        result = self._send("POST", [429, 429, 429])
        sent_count = len(self.methods_sent)
        self.assertEqual(sent_count, 3)
        self.assertIsInstance(result, requests.HTTPError)
        self.assertEqual(result.response.status_code, 429)

    def test_errors_leave_without_the_api_key(self):
        invalid_url = requests.exceptions.InvalidURL(f"bad {URL}")
        result = self._send("GET", [invalid_url])
        message = str(result)
        self.assertNotIn(SECRET_KEY, message)
        # The original, which holds the key, must not be printed as the context of a traceback.
        self.assertTrue(result.__suppress_context__)

    def _send(self, method: str, effects: list):
        """Returns what _send_request gives when each request in turn has the next effect: a status, or an error."""
        def send_fake_request(sent_method, url, **request_arguments):
            self.methods_sent.append(sent_method)
            sent_count = len(self.methods_sent)
            effect = effects[sent_count - 1]
            if isinstance(effect, Exception):
                raise effect
            return _make_response(effect)

        with mock.patch.object(http.requests, "request", send_fake_request), mock.patch.object(http.time, "sleep"):
            try:
                return http._send_request(method, URL)
            except Exception as error:
                return error


class ScrubSecretsTest(unittest.TestCase):
    """scrub_secrets removes keys in query strings, and the configured keys anywhere."""

    def test_query_parameter_and_configured_key(self):
        source = _make_source(BASE_URL, "CONFIGUREDKEY")
        sources = {"main": source}
        with mock.patch.object(secrets.config, "SOURCES", sources):
            text = secrets.scrub_secrets("GET /x?apiKey=OTHERKEY&a=1 header: CONFIGUREDKEY")
        self.assertNotIn("OTHERKEY", text)
        self.assertNotIn("CONFIGUREDKEY", text)
        self.assertIn("apiKey=***&a=1", text)

    def test_scrubbed_error_keeps_type_and_response(self):
        response = _make_response(404)
        error = requests.HTTPError(f"404 for url: {URL}", response=response)
        scrubbed_error = secrets.scrub_error(error)
        message = str(scrubbed_error)
        self.assertIsInstance(scrubbed_error, requests.HTTPError)
        self.assertIs(scrubbed_error.response, response)
        self.assertNotIn(SECRET_KEY, message)


class SmallHelpersTest(unittest.TestCase):
    """The helpers the tools share: flags as Backlog takes them, and results split by success."""

    def test_flag_text(self):
        true_text = api.make_flag_text(True)
        false_text = api.make_flag_text(False)
        self.assertEqual(true_text, TRUE_TEXT)
        self.assertEqual(false_text, FALSE_TEXT)

    def test_split_results(self):
        results = {"A-1": {"id": 1}, "A-2": {"error": "gone"}}
        parallel_outcome = api.split_results(["A-1", "A-2"], results)
        successes = parallel_outcome.get_successes()
        failures = parallel_outcome.get_failures()
        self.assertIsInstance(parallel_outcome, ParallelOutcome)
        self.assertEqual(successes, {"A-1": {"id": 1}})
        self.assertEqual(failures, {"A-2": "gone"})


def _make_source(base_url: str, api_key: str) -> Source:
    """Returns a source with the given base URL and API key."""
    source = Source()
    source.set_base_url(base_url)
    source.set_api_key(api_key)
    return source


def _make_response(status_code: int) -> requests.Response:
    """Returns a response with the given status code and nothing else."""
    response = requests.Response()
    response.status_code = status_code
    response.raw = mock.Mock()
    response.url = URL
    return response


if __name__ == "__main__":
    unittest.main()
