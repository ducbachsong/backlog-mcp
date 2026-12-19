"""Reduce verbose Backlog payloads to the fields worth putting in the model's context.

Backlog returns deeply nested objects; these helpers flatten them, collapsing
nested records to their names and truncating free text to the lengths in
configs/server_config.json.
"""

from .. import config


def slim_issue(issue: dict) -> dict:
    """Reduce a full Backlog issue to the fields worth showing in a list.

    Input:  issue: Raw issue dict from the Backlog API.
    Output: Flat dict — nested objects collapsed to their names, lists to name lists.
    """
    return {
        "issueKey":       issue.get("issueKey"),
        "summary":        issue.get("summary"),
        "status":         (issue.get("status") or {}).get("name"),
        "issueType":      (issue.get("issueType") or {}).get("name"),
        "priority":       (issue.get("priority") or {}).get("name"),
        "resolution":     (issue.get("resolution") or {}).get("name"),
        "assignee":       (issue.get("assignee") or {}).get("name"),
        "createdUser":    (issue.get("createdUser") or {}).get("name"),
        "category":       [c.get("name") for c in (issue.get("category") or [])],
        "milestone":      [m.get("name") for m in (issue.get("milestone") or [])],
        "version":        [v.get("name") for v in (issue.get("versions") or [])],
        "parentIssueId":  issue.get("parentIssueId"),
        "created":        issue.get("created"),
        "updated":        issue.get("updated"),
        "startDate":      issue.get("startDate"),
        "dueDate":        issue.get("dueDate"),
        "estimatedHours": issue.get("estimatedHours"),
        "actualHours":    issue.get("actualHours"),
    }


def comment_attachments(c: dict) -> list[dict]:
    """List the files a comment attached.

    Backlog stores comment files as issue attachments; the comment only points
    at them through its changeLog ('attachment' entries carrying
    attachmentInfo). An entry with an empty newValue records a removal, so it
    is skipped.

    Input:  c: Raw comment dict from the Backlog API.
    Output: [{'id', 'name'}] — ids usable with get_attachments.
    """
    out = []
    for ch in c.get("changeLog") or []:
        info = ch.get("attachmentInfo") or {}
        if ch.get("field") == "attachment" and info.get("id") and ch.get("newValue"):
            out.append({"id": info["id"], "name": info.get("name") or ch.get("newValue")})
    return out


def slim_comment(c: dict) -> dict:
    """Reduce a comment to id / author / timestamp / truncated body.

    Input:  c: Raw comment dict from the Backlog API.
    Output: Flat dict; content truncated to comment_text_length characters.
            'attachments' is present only when the comment attached files.
    """
    settings = config.SERVER_CONFIG
    out = {
        "id":      c.get("id"),
        "author":  (c.get("createdUser") or {}).get("name", ""),
        "created": (c.get("created") or "")[:settings.get_comment_time_length()],
        "content": (c.get("content") or "")[:settings.get_comment_text_length()],
    }
    files = comment_attachments(c)
    if files:
        out["attachments"] = files
    return out


def slim_wiki(w: dict) -> dict:
    """Reduce a wiki page to a listing entry.

    Input:  w: Raw wiki page dict from the Backlog API.
    Output: Flat dict; content truncated to wiki_text_length characters.
    """
    content = w.get("content") or ""
    length = config.SERVER_CONFIG.get_wiki_text_length()
    return {
        "id":          w.get("id"),
        "name":        w.get("name"),
        "tags":        [t.get("name") for t in (w.get("tags") or [])],
        "content":     content[:length] if content else "",
        "createdUser": (w.get("createdUser") or {}).get("name"),
        "created":     w.get("created"),
        "updated":     w.get("updated"),
    }


def slim_activity(a: dict) -> dict:
    """Reduce an activity-feed entry to a one-line summary.

    Input:  a: Raw activity dict from the Backlog API.
    Output: Flat dict; summary truncated to activity_summary_length characters.
    """
    content = a.get("content") or {}
    summary = content.get("summary") or content.get("key_id") or ""
    return {
        "id":          a.get("id"),
        "type":        a.get("type"),
        "project":     (a.get("project") or {}).get("projectKey", ""),
        "summary":     str(summary)[:config.SERVER_CONFIG.get_activity_summary_length()],
        "createdUser": (a.get("createdUser") or {}).get("name", ""),
        "created":     a.get("created"),
    }


def slim_notification(n: dict) -> dict:
    """Reduce a notification to id / read flag / reason / originating issue.

    Input:  n: Raw notification dict from the Backlog API.
    Output: Flat dict.
    """
    issue = n.get("issue") or {}
    return {
        "id":           n.get("id"),
        "alreadyRead":  n.get("alreadyRead"),
        "reason":       n.get("reason"),
        "issueKey":     issue.get("issueKey", ""),
        "issueSummary": issue.get("summary", ""),
        "sender":       (n.get("sender") or {}).get("name", ""),
        "created":      n.get("created"),
    }
