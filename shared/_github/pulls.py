"""Pull requests, the issues they close, and their conversation comments."""

import re
from urllib.parse import quote

from .client import (
    OpsError,
    api,
    api_list,
    fields,
    gh,
    git,
    in_cloud,
    parse_ref,
    repo_flags,
    repo_path,
)

CLOSES = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?[ \t]*"
    r"(?:https://github\.com/(?P<url_repo>[\w.-]+/[\w.-]+)/issues/"
    r"|(?P<repo>[\w.-]+/[\w.-]+)?#)(?P<n>\d+)\b",
    re.IGNORECASE,
)


def closed_issues(body, repo):
    """Numbers of the repo's issues a PR body closes with Closes, Fixes, or Resolves."""
    return [
        int(m["n"])
        for m in CLOSES.finditer(body or "")
        if (m["url_repo"] or m["repo"] or repo).lower() == repo.lower()
    ]


def pr_summary(pr):
    """The PR fields the skills use."""
    return {
        "number": pr["number"],
        "url": pr["html_url"],
        "title": pr["title"],
        "body": pr["body"] or "",
        "draft": pr["draft"],
        "base": pr["base"]["ref"],
        "head": pr["head"]["ref"],
        "changed_files": pr.get("changed_files"),
        "closes": closed_issues(pr["body"], pr["base"]["repo"]["full_name"]),
    }


def get_pr(number: int | None = None, *, repo=None, branch=None):
    """A PR, or a branch's open PR when no number is given; None if none."""
    if number is None:
        branch = branch or git("branch", "--show-current")
        if not branch:
            raise OpsError("not on a branch; pass --branch")
        owner = repo.split("/")[0] if repo else "{owner}"
        head = quote(f"{owner}:{branch}", safe=":{}")
        found = api(f"{repo_path(repo)}/pulls?head={head}&state=open")
        if not found:
            return None
        number = found[0]["number"]
    return pr_summary(api(f"{repo_path(repo)}/pulls/{number}"))


def issue_prs(ref):
    """The open PRs whose body closes the issue."""
    repo, n = parse_ref(ref)
    return [
        get_pr(pr["number"], repo=repo)
        for pr in api_list(f"{repo_path(repo)}/pulls?state=open&per_page=100")
        if n in closed_issues(pr["body"], pr["base"]["repo"]["full_name"])
    ]


def create_pr(*, title, body, base, head=None, draft=False, repo=None):
    """Open a PR; its number and URL."""
    head = head or git("branch", "--show-current")
    args = fields(title=title, body=body, base=base, head=head)
    pr = api(
        f"{repo_path(repo)}/pulls", *args, *(["-F", "draft=true"] if draft else [])
    )
    return {"number": pr["number"], "url": pr["html_url"]}


def edit_pr(number: int, *, title=None, body=None, base=None, repo=None) -> None:
    """Change a PR's title, body, or base."""
    args = fields(title=title, body=body, base=base)
    api(f"{repo_path(repo)}/pulls/{number}", "-X", "PATCH", *args)


def mark_ready(number: int, *, repo=None) -> None:
    """Mark a draft PR ready for review."""
    if in_cloud():
        gh(
            "api",
            f"{repo_path(repo)}/pulls/{number}/ccr/ready_for_review",
            "-X",
            "POST",
        )
    else:
        gh("pr", "ready", str(number), *repo_flags(repo))


def pr_comments(number, repo=None):
    """A PR's conversation comments, without inline review comments."""
    return api_list(f"{repo_path(repo)}/issues/{number}/comments?per_page=100")


def get_comment(comment_id, repo=None):
    """A conversation comment."""
    return api(f"{repo_path(repo)}/issues/comments/{comment_id}")


def edit_comment(comment_id, body, repo=None):
    """Replace a conversation comment's body."""
    path = f"{repo_path(repo)}/issues/comments/{comment_id}"
    api(path, "-X", "PATCH", *fields(body=body))
