"""source.py: one Backlog space configured in .env, which the tools name by its source name."""


class Source:
    """One configured Backlog space: its name, where it is, and the key that opens it."""

    def __init__(self) -> None:
        """Makes an empty source, which the reader fills with the setters."""
        self._name = ""  # The source name the tools take as `source`: the .env suffix, in lower case.
        self._api_key = ""  # The API key that opens the space.
        self._host = ""  # The space's host name.
        self._project_key = ""  # The key of the project the tools work in.
        self._base_url = ""  # The URL every endpoint path is added to.

    def get_name(self) -> str:
        return self._name

    def set_name(self, name: str) -> None:
        self._name = name

    def get_api_key(self) -> str:
        return self._api_key

    def set_api_key(self, api_key: str) -> None:
        self._api_key = api_key

    def get_host(self) -> str:
        return self._host

    def set_host(self, host: str) -> None:
        self._host = host

    def get_project_key(self) -> str:
        return self._project_key

    def set_project_key(self, project_key: str) -> None:
        self._project_key = project_key

    def get_base_url(self) -> str:
        return self._base_url

    def set_base_url(self, base_url: str) -> None:
        self._base_url = base_url
