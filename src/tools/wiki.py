"""wiki.py: the tools that read and edit the project's wiki pages."""

from typing import Any, Literal, Optional

from .. import api, attachment_upload
from ..api import USE_DEFAULT_SOURCE
from ..api.endpoints import WIKI_ATTACHMENTS_ENDPOINT, WIKI_ENDPOINT, WIKIS_COUNT_ENDPOINT, WIKIS_ENDPOINT
from ..app import mcp
from ..batch import batch_in_order, batch_in_parallel
from ..json_names import (
    ATTACHED_KEY, ATTACHMENT_IDS_KEY, CONTENT_KEY, COUNT_KEY, CREATE_TEXT, DELETE_TEXT, ID_KEY, KEYWORD_KEY,
    MAIL_NOTIFY_KEY, NAME_KEY, PROJECT_ID_KEY, PROJECT_ID_OR_KEY_KEY, UPDATE_TEXT,
)
from ..structures.error import NOTHING_TO_UPDATE, REQUIRED, Error
from ..structures.stash_entry import StashEntry

# The arguments an error names when they are missing.
NAME_AND_CONTENT_ARGUMENTS = "name and content"
WIKI_ID_ARGUMENT = "wiki_id"


@mcp.tool()
@batch_in_parallel
def get_wikis(source: str = USE_DEFAULT_SOURCE, wiki_id: int = 0, keyword: str = "", count_only: bool = False) -> Any:
    """List the project's wiki pages, read one page in full, or just count them.

    Args:
        source: Source name from get_sources. Empty = default source.
        wiki_id: 0 (default) = list pages. Non-zero = return that page in full.
        keyword: Filter the listing by page name. Empty = all. Ignored when
                 wiki_id is given.
        count_only: True = return only how many wiki pages the project has.

    Returns:
        {'count': int} when count_only=True; the full page dict (including
        content and attachments) when wiki_id is given; otherwise a list of slim
        page dicts whose content is truncated to 500 characters.
    """
    if count_only:
        return _count_wikis(source)
    if wiki_id:
        wiki_endpoint = WIKI_ENDPOINT.format(wiki_id=wiki_id)
        return api.get(source, wiki_endpoint)
    return _list_wikis(source, keyword)


@mcp.tool()
@batch_in_order
def manage_wiki_page(action: Literal[CREATE_TEXT, UPDATE_TEXT, DELETE_TEXT], source: str = USE_DEFAULT_SOURCE, wiki_id: int = 0, name: str = "", content: str = "", mail_notify: bool = False, attachments: Optional[list[str]] = None, embed_images: bool = True) -> dict:
    """Create, update or delete a wiki page, optionally attaching files.
    ⚠️ CONFIRM WITH USER — show the page name, content and files first; delete is
    IRREVERSIBLE.

    Args:
        action: 'create', 'update' or 'delete'.
        source: Source name from get_sources. Empty = default source.
        wiki_id: Page id from get_wikis. Required for update and delete.
        name: Page title. Required for create; empty on update = keep current.
        content: Page body (Backlog Markdown). Required for create; empty on
                 update = keep current.
        mail_notify: True sends an email notification to project members.
        attachments: Files to attach (create / update) — stash handles ('f1',
                     from get_attachments save=True or manage_files) and/or local
                     file paths inside the upload allowlist. On update, files
                     alone are enough; name/content may stay empty.
        embed_images: True (default) = image files not already referenced in
                      `content` are appended to it as inline images. Has no
                      effect when content is left unchanged on update.

    Returns:
        dict: the created / updated / deleted wiki page as returned by Backlog
        (plus 'attached': [file names] when files were given), or
        {'error': message} for a missing argument or a bad file ref.
    """
    mail_notify_text = api.make_flag_text(mail_notify)
    if action == DELETE_TEXT:
        return _delete_wiki_page(source, wiki_id, mail_notify_text)
    # Every attachment is checked before anything is written.
    entries = attachment_upload.prepare(attachments)
    if entries and embed_images and content:
        content = attachment_upload.embed_images(source, content, entries)
    if action == CREATE_TEXT:
        return _create_wiki_page(source, name, content, mail_notify_text, entries)
    return _update_wiki_page(source, wiki_id, name, content, mail_notify_text, entries)


def _count_wikis(source: str) -> dict:
    """Returns {'count': n}: how many wiki pages the source's project has."""
    project_key = api.read_project_key(source)
    count_json = api.get(source, WIKIS_COUNT_ENDPOINT, {PROJECT_ID_OR_KEY_KEY: project_key})
    wiki_count = count_json.get(COUNT_KEY, 0)
    return {COUNT_KEY: wiki_count}


def _list_wikis(source: str, keyword: str) -> list:
    """Returns the project's wiki pages, those whose name holds the keyword when one is given, slimmed."""
    project_key = api.read_project_key(source)
    parameters = {PROJECT_ID_OR_KEY_KEY: project_key}
    if keyword:
        parameters[KEYWORD_KEY] = keyword
    wikis = api.get(source, WIKIS_ENDPOINT, parameters)
    return api.slim_each(wikis, api.slim_wiki)


def _delete_wiki_page(source: str, wiki_id: int, mail_notify_text: str) -> dict:
    """Deletes a wiki page, and returns it."""
    if not wiki_id:
        raise Error(REQUIRED, WIKI_ID_ARGUMENT, "for action='delete'")
    wiki_endpoint = WIKI_ENDPOINT.format(wiki_id=wiki_id)
    return api.delete(source, wiki_endpoint, {MAIL_NOTIFY_KEY: mail_notify_text})


def _create_wiki_page(source: str, name: str, content: str, mail_notify_text: str, entries: list[StashEntry]) -> dict:
    """Creates a wiki page with its files, and returns it."""
    if not name or not content:
        raise Error(REQUIRED, NAME_AND_CONTENT_ARGUMENTS, "for action='create'")
    project_id = api.read_project_id(source)
    form = {PROJECT_ID_KEY: project_id, NAME_KEY: name, CONTENT_KEY: content, MAIL_NOTIFY_KEY: mail_notify_text}
    page_json = api.post(source, WIKIS_ENDPOINT, form)
    if entries:
        page_id = page_json[ID_KEY]
        _attach_to_wiki(source, page_id, entries)
        page_json[ATTACHED_KEY] = attachment_upload.list_filenames(entries)
    return page_json


def _update_wiki_page(source: str, wiki_id: int, name: str, content: str, mail_notify_text: str, entries: list[StashEntry]) -> dict:
    """Changes a wiki page's name or body and adds its files, and returns it; files alone are enough."""
    if not wiki_id:
        raise Error(REQUIRED, WIKI_ID_ARGUMENT, "for action='update'")
    changes = {}
    if name:
        changes[NAME_KEY] = name
    if content:
        changes[CONTENT_KEY] = content
    if not changes and not entries:
        raise Error(NOTHING_TO_UPDATE, "pass name, content or attachments")
    if changes:
        changes[MAIL_NOTIFY_KEY] = mail_notify_text
        wiki_endpoint = WIKI_ENDPOINT.format(wiki_id=wiki_id)
        page_json = api.patch(source, wiki_endpoint, changes)
    else:
        page_json = {ID_KEY: wiki_id}
    if entries:
        _attach_to_wiki(source, wiki_id, entries)
        page_json[ATTACHED_KEY] = attachment_upload.list_filenames(entries)
    return page_json


def _attach_to_wiki(source: str, wiki_id: int, entries: list[StashEntry]) -> list:
    """Uploads the files and attaches them to a wiki page, which takes files at an endpoint of its own."""
    attachment_ids = attachment_upload.upload(source, entries)
    attachments_endpoint = WIKI_ATTACHMENTS_ENDPOINT.format(target=wiki_id)
    return api.post(source, attachments_endpoint, {ATTACHMENT_IDS_KEY: attachment_ids})
