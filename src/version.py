"""version.py: the server's version, the one place it is written.

pyproject.toml reads it from here, app.py reports it to MCP clients in the initialize handshake, and get_sources
returns it. Change it here for every release.
"""

# The server's version number, MAJOR.MINOR.PATCH.
__version__ = "0.1.0"
