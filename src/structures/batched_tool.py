"""batched_tool.py: a tool that batch mode runs, with what it needs to check each call's arguments."""

from typing import Any, Callable


class BatchedTool:
    """A tool batch mode runs, with the model its arguments are checked against and the names of its parameters."""

    def __init__(self) -> None:
        """Makes an empty batched tool, which batch mode fills with the setters."""
        self._tool = None  # The tool's own function, without batch mode.
        self._argument_model = None  # The pydantic model FastMCP checks a direct call's arguments against.
        self._parameter_names = []  # The names of the tool's own parameters, which an item may set.
        self._required_names = []  # The names of the parameters the tool's own signature requires.

    def get_tool(self) -> Callable[..., Any]:
        return self._tool

    def set_tool(self, tool: Callable[..., Any]) -> None:
        self._tool = tool

    def get_argument_model(self) -> Any:
        return self._argument_model

    def set_argument_model(self, argument_model: Any) -> None:
        self._argument_model = argument_model

    def get_parameter_names(self) -> list[str]:
        return self._parameter_names

    def set_parameter_names(self, parameter_names: list[str]) -> None:
        self._parameter_names = parameter_names

    def get_required_names(self) -> list[str]:
        return self._required_names

    def set_required_names(self, required_names: list[str]) -> None:
        self._required_names = required_names
