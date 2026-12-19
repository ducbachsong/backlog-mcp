"""secrets.py: takes Backlog API keys out of anything that can reach the caller.

Backlog API v2 takes the key as an `apiKey` query parameter, so the key is part of every request URL, and `requests`
puts the whole URL in the message of HTTPError, ConnectionError and Timeout. Those messages reach the MCP client as
they are, which would put the key in the model's context, the chat transcript and any logs. This module stops that.
"""

import re

from .. import config
from ..structures.error import REQUEST_FAILED, Error

# The apiKey query parameter and its value, in any URL, whatever the case.
API_KEY_PATTERN = re.compile(r"(apiKey=)[^&\s'\"<>]+", re.IGNORECASE)
# What the apiKey parameter becomes: the parameter's name, then the mask.
MASKED_API_KEY_PARAMETER = r"\1***"
# What a key's value becomes wherever else it appears.
API_KEY_MASK = "***"
# The attributes of a requests exception that carry over to its scrubbed copy.
RESPONSE_ATTRIBUTE = "response"
REQUEST_ATTRIBUTE = "request"


def scrub_secrets(text) -> str:
    """Returns the text with every Backlog API key in it masked."""
    text_string = str(text)
    # The parameter pass catches keys in URLs, even keys of sources no longer configured; the value pass catches
    # keys outside a query string.
    scrubbed_text = API_KEY_PATTERN.sub(MASKED_API_KEY_PARAMETER, text_string)
    sources = config.SOURCES.values()
    for source in sources:
        api_key = source.get_api_key()
        if api_key:
            scrubbed_text = scrubbed_text.replace(api_key, API_KEY_MASK)
    return scrubbed_text


def scrub_error(error: Exception) -> Exception:
    """Returns a copy of a requests exception, of the same type, whose message holds no API key."""
    scrubbed_message = scrub_secrets(error)
    # The type and the response stay, so callers can still tell errors apart and read the status code.
    response = getattr(error, RESPONSE_ATTRIBUTE, None)
    request = getattr(error, REQUEST_ATTRIBUTE, None)
    error_type = type(error)
    try:
        return error_type(scrubbed_message, response=response, request=request)
    except Exception:
        # An exception type that takes other arguments becomes the project's own error.
        return Error(REQUEST_FAILED, scrubbed_message)
