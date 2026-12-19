"""sources.py: finds the Backlog space a source name stands for.

A source is one Backlog space configured in .env. Every function of this package takes a source name first; an empty
name stands for the default source.
"""

from .. import config
from ..structures.error import UNKNOWN_SOURCE, Error
from ..structures.source import Source

# The source name that stands for config.DEFAULT_SOURCE.
USE_DEFAULT_SOURCE = ""


def resolve_source_name(source_name: str) -> str:
    """Returns the source name, or the default source's name for an empty one."""
    stripped_name = source_name.strip()
    if stripped_name:
        return stripped_name
    return config.DEFAULT_SOURCE


def find_source(source_name: str) -> Source:
    """Returns the configured source of a source name; an unknown name raises an error that lists the known ones."""
    resolved_name = resolve_source_name(source_name)
    source = config.SOURCES.get(resolved_name)
    if source is None:
        source_names = list_source_names()
        raise Error(UNKNOWN_SOURCE, f"{resolved_name!r}", f"configured: {source_names}")
    return source


def list_source_names() -> list[str]:
    """Returns the name of every configured source."""
    return list(config.SOURCES)


def read_project_key(source_name: str) -> str:
    """Returns the key of the Backlog project a source works in."""
    source = find_source(source_name)
    return source.get_project_key()
