"""Issues, their blockers and sub-issues, and labels."""

import subprocess
import sys
from urllib.parse import quote

from .client import api, api_list, fields, in_cloud, issue_path, repo_of, repo_path

BOARD_STATUSES = ("In progress",)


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
        "parent": parent_url(issue),
        "comments": [
            {"author": (c["user"] or {}).get("login"), "body": c["body"]}
            for c in api_list(f"{path}/comments")
        ],
    }


def parent_url(issue):
    """The URL of an issue's parent issue, or None."""
    url = issue.get("parent_issue_url")
    return url and url.replace("https://api.github.com/repos/", "https://github.com/")


def create_issue(*, title, body, repo=None):
    """Open an issue; its number and URL."""
    issue = api(f"{repo_path(repo)}/issues", *fields(title=title, body=body))
    return {"number": issue["number"], "url": issue["html_url"]}


def edit_issue(ref, *, title=None, body=None, status=None) -> None:
    """Change an issue's title, body or status, and its board status too."""
    args = fields(title=title, body=body, status=status)
    issue = api(issue_path(ref), "-X", "PATCH", *args)
    if status in BOARD_STATUSES:
        set_board_status(issue, status)


def set_board_status(issue, status):
    """Set the Status column of the issue on each of its repo owner's boards."""
    if in_cloud():
        print("warning: boards are unreachable from the cloud", file=sys.stderr)
        return
    owner = repo_of(issue).split("/")[0]
    kind = "orgs" if api(f"users/{owner}")["type"] == "Organization" else "users"
    for project in api_list(f"{kind}/{owner}/projectsV2"):
        path = f"{kind}/{owner}/projectsV2/{project['number']}"
        item = next(
            (
                i
                for i in api_list(f"{path}/items")
                if (i.get("content") or {}).get("html_url") == issue["html_url"]
            ),
            None,
        )
        if not item:
            continue
        column = next(
            (f for f in api_list(f"{path}/fields") if f["name"] == "Status"), None
        )
        option = column and next(
            (o for o in column["options"] if o["name"]["raw"] == status), None
        )
        if option:
            api(
                f"{path}/items/{item['id']}",
                "-X",
                "PATCH",
                "-F",
                f"fields[][id]={column['id']}",
                "-f",
                f"fields[][value]={option['id']}",
            )


def issue_id(ref):
    """The REST id of an issue, which links between issues take."""
    return api(issue_path(ref))["id"]


def open_issues(path):
    """The open issues of a REST list."""
    return [
        {
            "number": i["number"],
            "title": i["title"],
            "url": i["html_url"],
            "repo": repo_of(i),
        }
        for i in api_list(path)
        if i["state"] == "open"
    ]


def add_blocker(ref, blocker) -> None:
    """Record that the issue is blocked by another one."""
    api(
        f"{issue_path(ref)}/dependencies/blocked_by",
        "-F",
        f"issue_id={issue_id(blocker)}",
    )


def open_blockers(ref):
    """The open issues blocking an issue."""
    return open_issues(f"{issue_path(ref)}/dependencies/blocked_by")


def add_sub_issue(parent, child) -> None:
    """Make an issue a sub-issue of another one."""
    api(f"{issue_path(parent)}/sub_issues", "-F", f"sub_issue_id={issue_id(child)}")


def sub_issues(ref):
    """An issue's open sub-issues, in order."""
    return open_issues(f"{issue_path(ref)}/sub_issues")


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
