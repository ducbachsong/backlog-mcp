"""Resolving a source name to the Backlog space it stands for.

A "source" is one configured Backlog space. Every helper in this package takes
one as its first argument; an empty string means config.DEFAULT_SOURCE.
"""

from .. import config
from ..structures.error import UNKNOWN_SOURCE, Error
from ..structures.source import Source


def source_name(source: str) -> str:
    """Resolve the empty-string shorthand to the default source's name.

    Input:  source: Source name, or '' for config.DEFAULT_SOURCE.
    Output: The source name (not checked against the configuration).
    """
    return (source or "").strip() or config.DEFAULT_SOURCE


def source_config(source: str) -> Source:
    """Resolve a source name to its configuration entry.

    Input:
        source: Source name (e.g. 'main'). Empty string = config.DEFAULT_SOURCE.
    Output:
        The configured Source.
    Raises:
        Error if the name is not configured (message lists valid names).
    """
    name = source_name(source)
    cfg = config.SOURCES.get(name)
    if not cfg:
        available = list(config.SOURCES.keys())
        raise Error(UNKNOWN_SOURCE, repr(name), f"configured: {available}")
    return cfg


def available_sources() -> list[str]:
    """List every configured source name.

    Input:  none.
    Output: list of source names, e.g. ['main', 'client_a'].
    """
    return list(config.SOURCES.keys())


def project_key(source: str) -> str:
    """Return the Backlog project key bound to a source.

    Input:  source: Source name. Empty = default source.
    Output: project key string, e.g. 'MYPROJ'.
    """
    configured = source_config(source)
    return configured.get_project_key()
