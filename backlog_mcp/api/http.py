"""The HTTP client: one retrying, key-scrubbing request path for all Backlog traffic.

Every call in this package funnels through `_request`, which is what makes the
API-key redaction in `.secrets` airtight — see `_request` for the details.
"""

import time
from contextlib import contextmanager
from typing import Any, Optional

import requests

from .. import config
from ..structures.error import BAD_ENDPOINT, REQUEST_FAILED, Error
from ..structures.download import Download
from ..structures.source import Source
from .secrets import scrub_secrets, scrubbed_error
from .sources import source_config


def _url(cfg: Source, endpoint: str) -> str:
    """Join a source's API base URL and an endpoint path, refusing path tricks.

    Tools validate the ids they put into paths (see common.check_issue_key);
    this is the backstop for every caller. `requests` resolves '..' segments,
    so 'KEY-1/../../projects/KEY' would otherwise reach a different endpoint,
    and '?' / '#' would smuggle in query parameters.

    Input:
        cfg: Source configuration from source_config.
        endpoint: Path below /api/v2, e.g. '/issues/KEY-1'.
    Output:
        The absolute request URL.
    Raises:
        Error when the path contains a '..' segment, '?' or '#'.
    """
    if "?" in endpoint or "#" in endpoint or ".." in endpoint.split("/"):
        raise Error(BAD_ENDPOINT, repr(endpoint))
    return f"{cfg.get_base_url()}{endpoint}"


def _can_resend(method: str, e: requests.exceptions.RequestException) -> bool:
    """Whether a request that failed with a network error may be sent again.

    A connect timeout means nothing reached Backlog, so any method is safe.
    Any other timeout or dropped connection may hit after Backlog already
    acted: resending a POST or PATCH could post the same comment or create the
    same issue twice, so only GET is retried then.
    """
    if isinstance(e, requests.exceptions.ConnectTimeout):
        return True
    return method == "GET"


def _request(method: str, url: str, **kwargs) -> requests.Response:
    """Send one HTTP request with retry on rate limit and transient network errors.

    Up to request_attempts attempts (configs/server_config.json): a growing
    wait on HTTP 429 (the request was refused, so resending is safe for every
    method), a fixed wait on network errors where _can_resend allows it.

    Every failure leaves here with its message scrubbed of the API key — this is
    the single choke point all Backlog traffic passes through, so scrubbing here
    covers both the errors callers catch and the ones that propagate uncaught to
    the MCP client. `raise ... from None` drops the original exception so the key
    cannot resurface through the __context__ chain in a traceback.

    Input:
        method: HTTP verb ('GET', 'POST', 'PATCH', 'DELETE').
        url: Absolute request URL.
        **kwargs: Passed straight to requests.request (params, data, files...).
    Output:
        requests.Response with a 2xx status.
    Raises:
        requests.HTTPError for non-2xx responses (including a 429 that outlasts
        the retries), or the network error once it cannot or may not be retried.
    """
    settings = config.SERVER_CONFIG
    attempts = settings.get_request_attempts()
    rate_limit_wait = settings.get_rate_limit_first_wait_seconds()
    for attempt in range(attempts):
        is_last = attempt == attempts - 1
        try:
            r = requests.request(method, url, timeout=settings.get_request_timeout_seconds(), **kwargs)
            if r.status_code == 429 and not is_last:
                r.close()
                time.sleep(rate_limit_wait)
                rate_limit_wait *= settings.get_rate_limit_wait_factor()
                continue
            r.raise_for_status()
            return r
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            if is_last or not _can_resend(method, e):
                raise scrubbed_error(e) from None
            time.sleep(settings.get_network_retry_wait_seconds())
        except requests.exceptions.RequestException as e:
            raise scrubbed_error(e) from None
    # Unreachable: the last attempt always returns or raises above.
    raise Error(REQUEST_FAILED, scrub_secrets(url))


def get(source: str, endpoint: str, params: Optional[dict] = None,
        list_params: Optional[dict] = None) -> Any:
    """GET a Backlog endpoint and return the decoded JSON.

    Input:
        source: Source name. Empty = default source.
        endpoint: Path below /api/v2, e.g. '/issues'.
        params: Single-value query params, e.g. {'count': 20}.
        list_params: Repeated query params, e.g. {'statusId[]': [1, 2]}.
    Output:
        Parsed JSON — dict or list depending on the endpoint.
    """
    cfg = source_config(source)
    p = list((params or {}).items()) + [("apiKey", cfg.get_api_key())]
    for k, vals in (list_params or {}).items():
        for v in (vals if isinstance(vals, list) else [vals]):
            p.append((k, v))
    return _request("GET", _url(cfg, endpoint), params=p).json()


def post(source: str, endpoint: str, data: Optional[dict] = None, files: Optional[dict] = None,
         extra_params: Optional[list] = None) -> Any:
    """POST a form-encoded body to a Backlog endpoint.

    Input:
        source: Source name. Empty = default source.
        endpoint: Path below /api/v2, e.g. '/issues'.
        data: Form fields. A list value is sent as repeated keys ('categoryId[]').
        files: Optional multipart file payload.
        extra_params: Extra query-string tuples appended before apiKey.
    Output:
        Parsed JSON of the created resource.
    """
    cfg = source_config(source)
    p = (extra_params or []) + [("apiKey", cfg.get_api_key())]
    return _request("POST", _url(cfg, endpoint), params=p, data=data, files=files).json()


def patch(source: str, endpoint: str, data: Optional[dict] = None,
          extra_params: Optional[list] = None) -> Any:
    """PATCH a form-encoded body to a Backlog endpoint (partial update).

    Input:
        source: Source name. Empty = default source.
        endpoint: Path below /api/v2, e.g. '/issues/KEY-1'.
        data: Only the fields to change. A list value is sent as repeated keys.
        extra_params: Extra query-string tuples appended before apiKey.
    Output:
        Parsed JSON of the updated resource.
    """
    cfg = source_config(source)
    p = (extra_params or []) + [("apiKey", cfg.get_api_key())]
    return _request("PATCH", _url(cfg, endpoint), params=p, data=data).json()


def delete(source: str, endpoint: str, params: Optional[dict] = None) -> Any:
    """DELETE a Backlog resource.

    Input:
        source: Source name. Empty = default source.
        endpoint: Path below /api/v2, e.g. '/issues/KEY-1'.
        params: Extra query params (e.g. substituteIssueTypeId).
    Output:
        Parsed JSON of the deleted resource.
    """
    cfg = source_config(source)
    p = list((params or {}).items()) + [("apiKey", cfg.get_api_key())]
    return _request("DELETE", _url(cfg, endpoint), params=p).json()


def upload(source: str, name: str, data: bytes, mime: str = "") -> dict:
    """Stage a file in the space with POST /space/attachment.

    This alone changes nothing visible in Backlog — no comment, no history
    entry. The returned id is linked by passing it as `attachmentId[]` to the
    issue / comment / wiki request that should carry the file.

    `data` is bytes rather than a file object so a 429 retry can resend it.

    Input:
        source: Source name — the space the file will be attached in.
        name: Filename Backlog stores (and inline-image references match on).
        data: File contents.
        mime: Content type. Blank = the default type in configs/file_type_config.json.
    Output:
        {'id', 'name', 'size'} — `id` is single-use.
    """
    return post(source, "/space/attachment",
                files={"file": (name, data, mime or config.FILE_TYPE_CONFIG.get_default_mime_type())})


def _scrubbed_chunks(r: requests.Response):
    """Iterate a streamed body, scrubbing any mid-transfer network error."""
    try:
        yield from r.iter_content(config.SERVER_CONFIG.get_download_chunk_bytes())
    except requests.exceptions.RequestException as e:
        raise scrubbed_error(e) from None


@contextmanager
def stream(source: str, endpoint: str):
    """GET a binary resource without loading it into memory.

    Input:
        source: Source name. Empty = default source.
        endpoint: Attachment path, e.g. '/issues/KEY-1/attachments/99'.
    Output (as context manager):
        A Download: the Content-Type header value and the byte chunks. The
        connection is closed when the block exits.
    """
    cfg = source_config(source)
    r = _request("GET", _url(cfg, endpoint),
                 params=[("apiKey", cfg.get_api_key())], stream=True)
    try:
        download = Download()
        download.set_content_type(r.headers.get("Content-Type", config.FILE_TYPE_CONFIG.get_default_mime_type()))
        download.set_chunks(_scrubbed_chunks(r))
        yield download
    finally:
        r.close()
