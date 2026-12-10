"""Issues, their blockers, and labels."""

import subprocess
from urllib.parse import quote

from .client import api, api_list, fields, parse_ref, repo_of, repo_path


def get_issue(ref):
    """An issue with all its comments."""
    repo, n = parse_ref(ref)
    path = f"{repo_path(repo)}/issues/{n}"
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
            for c in api_list(f"{path}/comments?per_page=100")
        ],
    }


def create_issue(*, title, body, repo=None):
    """Open an issue; its number and URL."""
    issue = api(f"{repo_path(repo)}/issues", *fields(title=title, body=body))
    return {"number": issue["number"], "url": issue["html_url"]}


def edit_issue(ref, *, title=None, body=None) -> None:
    """Change an issue's title or body."""
    repo, n = parse_ref(ref)
    api(f"{repo_path(repo)}/issues/{n}", "-X", "PATCH", *fields(title=title, body=body))


def add_blocker(ref, blocker) -> None:
    """Record that the issue is blocked by another one."""
    repo, n = parse_ref(ref)
    blocker_repo, blocker_n = parse_ref(blocker)
    blocker_id = api(f"{repo_path(blocker_repo)}/issues/{blocker_n}")["id"]
    path = f"{repo_path(repo)}/issues/{n}/dependencies/blocked_by"
    api(path, "-F", f"issue_id={blocker_id}")


def open_blockers(ref):
    """The open issues blocking an issue."""
    repo, n = parse_ref(ref)
    return [
        {
            "number": b["number"],
            "title": b["title"],
            "url": b["html_url"],
            "repo": repo_of(b),
        }
        for b in api_list(f"{repo_path(repo)}/issues/{n}/dependencies/blocked_by")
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
    repo, n = parse_ref(ref)
    api(f"{repo_path(repo)}/issues/{n}/labels", "-f", f"labels[]={name}")
