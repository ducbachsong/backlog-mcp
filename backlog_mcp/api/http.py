"""http.py: the one path every request to Backlog takes, which retries and scrubs the API key.

Every request of this package goes through `_send_request`. Because it is the only way out, scrubbing the key from its
errors there covers both the errors callers catch and the ones that reach the MCP client.
"""

import time
from contextlib import contextmanager
from typing import Any, Iterator, Optional

import requests

from .. import config
from ..json_names import API_KEY_KEY, FALSE_TEXT, FILE_KEY, TRUE_TEXT
from ..structures.download import Download
from ..structures.error import BAD_ENDPOINT, REQUEST_FAILED, Error
from ..structures.source import Source
from .endpoints import SPACE_ATTACHMENT_ENDPOINT
from .secrets import scrub_error, scrub_secrets
from .sources import find_source

# The HTTP methods the server sends.
GET_METHOD = "GET"
POST_METHOD = "POST"
PATCH_METHOD = "PATCH"
DELETE_METHOD = "DELETE"
# The status Backlog answers with when its rate limit refuses a request.
TOO_MANY_REQUESTS_STATUS = 429
# The header that names a download's MIME type.
CONTENT_TYPE_HEADER = "Content-Type"
# The parts of an endpoint that could take a request somewhere else: a query, a fragment, or a step up.
QUERY_MARK = "?"
FRAGMENT_MARK = "#"
PARENT_FOLDER_SEGMENT = ".."
PATH_SEPARATOR = "/"


def get(source_name: str, endpoint: str, parameters: Optional[dict] = None, list_parameters: Optional[dict] = None) -> Any:
    """Sends a GET to a Backlog endpoint, with single-value and repeated query parameters, and returns its JSON."""
    source = find_source(source_name)
    query = _make_query(source, parameters)
    _add_list_parameters(query, list_parameters)
    url = make_url(source, endpoint)
    response = _send_request(GET_METHOD, url, params=query)
    return response.json()


def post(source_name: str, endpoint: str, data: Optional[dict] = None, files: Optional[dict] = None) -> Any:
    """Sends a form to a Backlog endpoint with POST, and returns the JSON of what it created."""
    source = find_source(source_name)
    query = _make_query(source, None)
    url = make_url(source, endpoint)
    response = _send_request(POST_METHOD, url, params=query, data=data, files=files)
    return response.json()


def patch(source_name: str, endpoint: str, data: Optional[dict] = None) -> Any:
    """Sends the fields to change to a Backlog endpoint with PATCH, and returns the JSON of what it changed."""
    source = find_source(source_name)
    query = _make_query(source, None)
    url = make_url(source, endpoint)
    response = _send_request(PATCH_METHOD, url, params=query, data=data)
    return response.json()


def delete(source_name: str, endpoint: str, parameters: Optional[dict] = None) -> Any:
    """Deletes a Backlog resource, and returns the JSON of what it deleted."""
    source = find_source(source_name)
    query = _make_query(source, parameters)
    url = make_url(source, endpoint)
    response = _send_request(DELETE_METHOD, url, params=query)
    return response.json()


def upload_file(source_name: str, filename: str, data: bytes, mime_type: str = "") -> dict:
    """Stages a file in a space, and returns its id, name and size; the id attaches it to one later write."""
    # Staging changes nothing visible in Backlog. The data is bytes rather than a file object, so a retry after a
    # rate limit can send it again.
    if not mime_type:
        mime_type = config.FILE_TYPE_CONFIG.get_default_mime_type()
    file_part = (filename, data, mime_type)
    files = {FILE_KEY: file_part}
    return post(source_name, SPACE_ATTACHMENT_ENDPOINT, files=files)


@contextmanager
def open_download(source_name: str, endpoint: str) -> Iterator[Download]:
    """Opens a file in Backlog for reading a piece at a time, and closes it when the block ends."""
    source = find_source(source_name)
    query = _make_query(source, None)
    url = make_url(source, endpoint)
    response = _send_request(GET_METHOD, url, params=query, stream=True)
    try:
        default_mime_type = config.FILE_TYPE_CONFIG.get_default_mime_type()
        content_type = response.headers.get(CONTENT_TYPE_HEADER, default_mime_type)
        chunks = _read_scrubbed_chunks(response)
        download = Download()
        download.set_content_type(content_type)
        download.set_chunks(chunks)
        yield download
    finally:
        response.close()


def make_flag_text(flag: bool) -> str:
    """Returns a yes or no as Backlog's forms and queries take it: 'true' or 'false'."""
    if flag:
        return TRUE_TEXT
    return FALSE_TEXT


def make_url(source: Source, endpoint: str) -> str:
    """Returns a source's base URL with the endpoint added, refusing an endpoint that could lead somewhere else."""
    # The tools check the ids they put into endpoints; this is the check behind them all. requests resolves '..',
    # so 'KEY-1/../../projects/KEY' would reach another endpoint, and '?' or '#' would add query parameters.
    segments = endpoint.split(PATH_SEPARATOR)
    has_query = QUERY_MARK in endpoint
    has_fragment = FRAGMENT_MARK in endpoint
    has_parent_segment = PARENT_FOLDER_SEGMENT in segments
    if has_query or has_fragment or has_parent_segment:
        raise Error(BAD_ENDPOINT, f"{endpoint!r}")
    base_url = source.get_base_url()
    return f"{base_url}{endpoint}"


def _make_query(source: Source, parameters: Optional[dict]) -> list:
    """Returns the query as a list of name and value pairs: the parameters given, then the API key."""
    query = []
    if parameters:
        for parameter_name in parameters:
            parameter = (parameter_name, parameters[parameter_name])
            query.append(parameter)
    api_key = source.get_api_key()
    api_key_parameter = (API_KEY_KEY, api_key)
    query.append(api_key_parameter)
    return query


def _add_list_parameters(query: list, list_parameters: Optional[dict]) -> None:
    """Adds each repeated parameter to the query once for each of its values."""
    if not list_parameters:
        return
    for parameter_name in list_parameters:
        values = list_parameters[parameter_name]
        if not isinstance(values, list):
            values = [values]
        for value in values:
            parameter = (parameter_name, value)
            query.append(parameter)


def _send_request(method: str, url: str, **request_arguments) -> requests.Response:
    """Sends one request, again after a rate limit or a network error where that is safe, and returns a 2xx response."""
    server_config = config.SERVER_CONFIG
    attempts = server_config.get_request_attempts()
    timeout_seconds = server_config.get_request_timeout_seconds()
    rate_limit_wait_seconds = server_config.get_rate_limit_first_wait_seconds()
    attempt_numbers = range(attempts)
    for attempt in attempt_numbers:
        is_last_attempt = attempt == attempts - 1
        try:
            response = requests.request(method, url, timeout=timeout_seconds, **request_arguments)
            is_rate_limited = response.status_code == TOO_MANY_REQUESTS_STATUS
            # A request the rate limit refused never acted, so it is safe to send again whatever its method.
            if is_rate_limited and not is_last_attempt:
                response.close()
                time.sleep(rate_limit_wait_seconds)
                rate_limit_wait_seconds = rate_limit_wait_seconds * server_config.get_rate_limit_wait_factor()
                continue
            response.raise_for_status()
            return response
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as error:
            is_safe_to_resend = _is_safe_to_resend(method, error)
            # `from None` drops the original exception, so the key cannot come back through its context.
            if is_last_attempt or not is_safe_to_resend:
                raise scrub_error(error) from None
            network_retry_wait_seconds = server_config.get_network_retry_wait_seconds()
            time.sleep(network_retry_wait_seconds)
        except requests.exceptions.RequestException as error:
            raise scrub_error(error) from None
    # Never reached: the last attempt returns or raises above.
    scrubbed_url = scrub_secrets(url)
    raise Error(REQUEST_FAILED, scrubbed_url)


def _is_safe_to_resend(method: str, error: requests.exceptions.RequestException) -> bool:
    """Whether a request that failed with a network error may be sent again without acting twice."""
    # A connect timeout means nothing reached Backlog. Any other timeout or dropped connection may come after Backlog
    # acted, and sending a POST again could post the same comment twice, so only a GET is sent again then.
    if isinstance(error, requests.exceptions.ConnectTimeout):
        return True
    return method == GET_METHOD


def _read_scrubbed_chunks(response: requests.Response) -> Iterator[bytes]:
    """Yields a download's bytes a piece at a time, scrubbing the key from a network error midway."""
    chunk_bytes = config.SERVER_CONFIG.get_download_chunk_bytes()
    try:
        yield from response.iter_content(chunk_bytes)
    except requests.exceptions.RequestException as error:
        raise scrub_error(error) from None
