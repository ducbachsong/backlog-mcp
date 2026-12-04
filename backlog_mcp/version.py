"""The server's version: the single place it is defined.

pyproject.toml reads it from here (hatch dynamic version), app.py reports it
to MCP clients as serverInfo.version in the initialize handshake, and
get_sources returns it. Bump it here for every release.
"""

__version__ = "0.1.0"
