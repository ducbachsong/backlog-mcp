"""mentioned_comment.py: a comment body with real mention tokens in it, and the users it notifies."""


class MentionedComment:
    """A comment body with a mention token for each mentioned user, and the ids of the users to notify."""

    def __init__(self) -> None:
        """Makes an empty comment, which apply_mentions fills with the setters."""
        self._body = ""  # The comment body, with a mention token for each mentioned user.
        self._user_ids = []  # The ids of the users to notify; empty when nobody is mentioned.

    def get_body(self) -> str:
        return self._body

    def set_body(self, body: str) -> None:
        self._body = body

    def get_user_ids(self) -> list:
        return self._user_ids

    def set_user_ids(self, user_ids: list) -> None:
        self._user_ids = user_ids
