"""parallel_outcome.py: what a job run on several keys at once gave: each key's result, or why it failed."""

from typing import Any


class ParallelOutcome:
    """The results of a job run on several keys at once, split into the keys it worked for and the keys it failed for."""

    def __init__(self) -> None:
        """Makes an empty outcome, which split_results fills with the add methods."""
        self._successes = {}  # Each key the job worked for, with its result, in the keys' order.
        self._failures = {}  # Each key the job failed for, with the error's message, in the keys' order.

    def get_successes(self) -> dict:
        return self._successes

    def set_successes(self, successes: dict) -> None:
        self._successes = successes

    def get_failures(self) -> dict:
        return self._failures

    def set_failures(self, failures: dict) -> None:
        self._failures = failures

    def add_success(self, key: Any, result: Any) -> None:
        """Records a key the job worked for, with its result."""
        self._successes[key] = result

    def add_failure(self, key: Any, message: str) -> None:
        """Records a key the job failed for, with the error's message."""
        self._failures[key] = message
