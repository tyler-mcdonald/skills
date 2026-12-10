"""Running gh and git, and the argument and reference helpers every module shares."""

import json
import os
import re
import subprocess
from pathlib import Path

GH_TIMEOUT_SECONDS = 60
REF = re.compile(r"^(?:(?P<repo>[\w.-]+/[\w.-]+)#|#)?(?P<n>\d+)$")
URL = re.compile(
    r"^https://github\.com/(?P<repo>[\w.-]+/[\w.-]+)/(?:issues|pull)/(?P<n>\d+)"
    r"(?:[/?#].*)?$"
)


class OpsError(Exception):
    """A failure to report as is, without a traceback."""


def gh(*args, timeout=GH_TIMEOUT_SECONDS):
    """Stdout of a gh command; raises if it fails or hangs."""
    return subprocess.run(
        ["gh", *args], check=True, capture_output=True, text=True, timeout=timeout
    ).stdout


def git(*args):
    """Stdout of a git command, stripped."""
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def current_branch():
    """The checked-out branch; raises on a detached HEAD."""
    branch = git("branch", "--show-current")
    if not branch:
        raise OpsError("not on a branch; pass --branch")
    return branch


def in_cloud():
    """Whether this is a Claude Code cloud session, where GraphQL is blocked."""
    return os.environ.get("CLAUDE_CODE_REMOTE") == "true"


def repo_path(repo):
    """The REST path of a repo; gh fills in the placeholders from the checkout."""
    return f"repos/{repo or '{owner}/{repo}'}"


def repo_flags(repo):
    """The `-R` flag for gh's non-API commands."""
    return ["-R", repo] if repo else []


def field(key, value):
    """A `-f key=value` argument, or `-F key=@file` so gh reads a Path itself."""
    return (
        ("-F", f"{key}=@{value}")
        if isinstance(value, Path)
        else ("-f", f"{key}={value}")
    )


def fields(**values):
    """Field arguments for the values that are set."""
    return [arg for k, v in values.items() if v is not None for arg in field(k, v)]


def api(path, *args):
    """Parsed JSON of a REST call, or None when it returns no body."""
    out = gh("api", path, *args)
    return json.loads(out) if out.strip() else None


def api_list(path):
    """Every item of a paginated REST list, fetched 100 per page."""
    page_size = f"{'&' if '?' in path else '?'}per_page=100"
    pages = json.loads(gh("api", "--paginate", "--slurp", path + page_size))
    return [item for page in pages for item in page]


def parse_ref(ref):
    """(repo or None, number) of an issue or PR reference."""
    ref = ref.strip()
    match = URL.match(ref) or REF.match(ref)
    if not match:
        raise OpsError(f"not an issue reference: {ref}")
    return match["repo"], int(match["n"])


def issue_path(ref):
    """The REST path of an issue or PR reference."""
    repo, n = parse_ref(ref)
    return f"{repo_path(repo)}/issues/{n}"


def repo_of(item):
    """The `owner/name` of an issue's or PR's repo."""
    return item["repository_url"].removeprefix("https://api.github.com/repos/")
