"""Issues, their blockers, and labels."""

import subprocess
from urllib.parse import quote

from .client import api, api_list, fields, issue_path, repo_of, repo_path


def get_issue(ref):
    """An issue with all its comments."""
    path = issue_path(ref)
    issue = api(path)
    return {
        "number": issue["number"],
        "repo": repo_of(issue),
        "title": issue["title"],
        "body": issue["body"] or "",
        "url": issue["html_url"],
        "state": issue["state"],
        "comments": [
            {"author": (c["user"] or {}).get("login"), "body": c["body"]}
            for c in api_list(f"{path}/comments")
        ],
    }


def create_issue(*, title, body, repo=None):
    """Open an issue; its number and URL."""
    issue = api(f"{repo_path(repo)}/issues", *fields(title=title, body=body))
    return {"number": issue["number"], "url": issue["html_url"]}


def edit_issue(ref, *, title=None, body=None, status=None) -> None:
    """Change an issue's title, body or status."""
    api(issue_path(ref), "-X", "PATCH", *fields(title=title, body=body, status=status))


def add_blocker(ref, blocker) -> None:
    """Record that the issue is blocked by another one."""
    blocker_id = api(issue_path(blocker))["id"]
    api(f"{issue_path(ref)}/dependencies/blocked_by", "-F", f"issue_id={blocker_id}")


def open_blockers(ref):
    """The open issues blocking an issue."""
    return [
        {
            "number": b["number"],
            "title": b["title"],
            "url": b["html_url"],
            "repo": repo_of(b),
        }
        for b in api_list(f"{issue_path(ref)}/dependencies/blocked_by")
        if b["state"] == "open"
    ]


def ensure_label(name, *, color=None, description=None, repo=None) -> None:
    """Create the label if the repo doesn't have it yet."""
    try:
        api(f"{repo_path(repo)}/labels/{quote(name, safe='')}")
    except subprocess.CalledProcessError as error:
        if "HTTP 404" not in (error.stderr or ""):
            raise
        label = fields(name=name, color=color, description=description)
        api(f"{repo_path(repo)}/labels", *label)


def add_label(ref, name) -> None:
    """Add a label to an issue or PR."""
    api(f"{issue_path(ref)}/labels", "-f", f"labels[]={name}")
