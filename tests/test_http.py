"""Tests for the HTTP layer: path guard, retry policy and key scrubbing (backlog_mcp.api.http/secrets)."""

import importlib
import unittest
from unittest import mock

import requests

http = importlib.import_module("backlog_mcp.api.http")
secrets = importlib.import_module("backlog_mcp.api.secrets")
from backlog_mcp.structures.error import Error  # noqa: E402
from backlog_mcp.structures.source import Source  # noqa: E402

_URL = "https://space.backlog.com/api/v2/issues?apiKey=SECRETKEY"


def _source(base_url: str = "B", api_key: str = "") -> Source:
    """A Source with the given base URL and API key."""
    source = Source()
    source.set_base_url(base_url)
    source.set_api_key(api_key)
    return source


def _response(status: int) -> requests.Response:
    """A minimal Response with the given status code."""
    r = requests.Response()
    r.status_code = status
    r.raw = mock.Mock()
    r.url = _URL
    return r


class UrlGuardTest(unittest.TestCase):
    """_url refuses endpoints that would reach a different path or add query params."""

    def test_plain_endpoint(self):
        self.assertEqual(http.make_url(_source(), "/issues/A-1"), "B/issues/A-1")

    def test_rejects_dot_segments_query_and_fragment(self):
        for bad in ["/issues/A-1/../../projects/A", "/issues/A-1?x=1", "/issues/A-1#x", "/.."]:
            with self.subTest(endpoint=bad):
                with self.assertRaises(Error):
                    http.make_url(_source(), bad)

    def test_allows_dots_inside_a_segment(self):
        self.assertEqual(http.make_url(_source(), "/files/a..b"), "B/files/a..b")


class RetryPolicyTest(unittest.TestCase):
    """_request resends only when that cannot duplicate a write."""

    def _run(self, method: str, effects: list):
        """Call _request with requests.request replaced by `effects`; return (calls, result)."""
        calls = []

        def fake_request(m, url, **kwargs):
            calls.append(m)
            effect = effects[len(calls) - 1]
            if isinstance(effect, Exception):
                raise effect
            return _response(effect)

        with mock.patch.object(http.requests, "request", fake_request), \
                mock.patch.object(http.time, "sleep"):
            try:
                result = http._send_request(method, _URL)
            except Exception as e:  # the test inspects whatever was raised
                result = e
        return len(calls), result

    def test_post_read_timeout_is_not_resent(self):
        calls, result = self._run("POST", [requests.exceptions.ReadTimeout("t"), 201])
        self.assertEqual(calls, 1)
        self.assertIsInstance(result, requests.exceptions.ReadTimeout)

    def test_post_connection_reset_is_not_resent(self):
        calls, result = self._run("POST", [requests.exceptions.ConnectionError("reset"), 201])
        self.assertEqual(calls, 1)
        self.assertIsInstance(result, requests.exceptions.ConnectionError)

    def test_connect_timeout_is_resent_for_any_method(self):
        calls, result = self._run("PATCH", [requests.exceptions.ConnectTimeout("t"), 200])
        self.assertEqual((calls, result.status_code), (2, 200))

    def test_get_read_timeout_is_resent(self):
        calls, result = self._run("GET", [requests.exceptions.ReadTimeout("t"), 200])
        self.assertEqual((calls, result.status_code), (2, 200))

    def test_rate_limit_is_resent_then_reported_as_429(self):
        calls, result = self._run("POST", [429, 429, 429])
        self.assertEqual(calls, 3)
        self.assertIsInstance(result, requests.HTTPError)
        self.assertEqual(result.response.status_code, 429)

    def test_errors_leave_without_the_api_key(self):
        _, result = self._run("GET", [requests.exceptions.InvalidURL(f"bad {_URL}")])
        self.assertNotIn("SECRETKEY", str(result))
        # The unscrubbed original must not be printed as context in a traceback.
        self.assertTrue(result.__suppress_context__)


class ScrubSecretsTest(unittest.TestCase):
    """scrub_secrets removes keys in query strings and configured key values anywhere."""

    def test_query_parameter_and_configured_key(self):
        sources = {"main": _source(api_key="CONFIGUREDKEY")}
        with mock.patch.object(secrets.config, "SOURCES", sources):
            text = secrets.scrub_secrets("GET /x?apiKey=OTHERKEY&a=1 header: CONFIGUREDKEY")
        self.assertNotIn("OTHERKEY", text)
        self.assertNotIn("CONFIGUREDKEY", text)
        self.assertIn("apiKey=***&a=1", text)

    def test_scrubbed_error_keeps_type_and_response(self):
        response = _response(404)
        error = requests.HTTPError(f"404 for url: {_URL}", response=response)
        scrubbed = secrets.scrub_error(error)
        self.assertIsInstance(scrubbed, requests.HTTPError)
        self.assertIs(scrubbed.response, response)
        self.assertNotIn("SECRETKEY", str(scrubbed))


if __name__ == "__main__":
    unittest.main()
