#!/usr/bin/env python3
"""Every GitHub call the skills make, in one place.

Skills run it as a command (`github_ops.py <command> ...`, see `--help`); Python
scripts import its functions. `repo` is `owner/name`; leave it out to use the
current checkout's repo. Issue references can be a number, `owner/repo#N`, or a URL.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from itertools import takewhile
from pathlib import Path
from urllib.parse import quote

GH_TIMEOUT_SECONDS = 60
RUNS_WAIT_SECONDS = 2 * 60
RUNS_POLL_SECONDS = 15
PASSING = {"success", "skipped", "neutral"}
CLOSES = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?[ \t]*"
    r"(?:https://github\.com/(?P<url_repo>[\w.-]+/[\w.-]+)/issues/"
    r"|(?P<repo>[\w.-]+/[\w.-]+)?#)(?P<n>\d+)\b",
    re.IGNORECASE,
)
REF = re.compile(r"^(?:(?P<repo>[\w.-]+/[\w.-]+)#|#)?(?P<n>\d+)$")
URL = re.compile(
    r"^https://github\.com/(?P<repo>[\w.-]+/[\w.-]+)/(?:issues|pull)/(?P<n>\d+)"
    r"(?:[/?#].*)?$"
)
THREADS_QUERY = """
query($owner: String!, $repo: String!, $pr: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $pr) {
      reviewThreads(first: 100) {
        nodes {
          isResolved
          path
          line
          comments(first: 100) {
            nodes { databaseId author { login __typename } body }
          }
          lastComment: comments(last: 1) {
            nodes { author { login __typename } }
          }
        }
      }
    }
  }
}
"""


class OpsError(Exception):
    """A failure to report as is, without a traceback."""


# Plumbing


def gh(*args, timeout=GH_TIMEOUT_SECONDS):
    """Stdout of a gh command; raises if it fails or hangs."""
    return subprocess.run(
        ["gh", *args], check=True, capture_output=True, text=True, timeout=timeout
    ).stdout


def git(*args):
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout.strip()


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
    """Every item of a paginated REST list."""
    pages = json.loads(gh("api", "--paginate", "--slurp", path))
    return [item for page in pages for item in page]


def parse_ref(ref):
    """(repo or None, number) of an issue or PR reference."""
    ref = ref.strip()
    match = URL.match(ref) or REF.match(ref)
    if not match:
        raise OpsError(f"not an issue reference: {ref}")
    return match["repo"], int(match["n"])


def closed_issues(body, repo):
    """Numbers of the repo's issues a PR body closes with Closes, Fixes, or Resolves."""
    return [
        int(m["n"])
        for m in CLOSES.finditer(body or "")
        if (m["url_repo"] or m["repo"] or repo).lower() == repo.lower()
    ]


def repo_of(item):
    """The `owner/name` of an issue's or PR's repo."""
    return item["repository_url"].removeprefix("https://api.github.com/repos/")


# Issues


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


def create_issue(title, body, repo=None):
    issue = api(f"{repo_path(repo)}/issues", *fields(title=title, body=body))
    return {"number": issue["number"], "url": issue["html_url"]}


def edit_issue(ref, title=None, body=None):
    repo, n = parse_ref(ref)
    api(f"{repo_path(repo)}/issues/{n}", "-X", "PATCH", *fields(title=title, body=body))


def add_blocker(ref, blocker_ref):
    """Record that the issue is blocked by another one."""
    repo, n = parse_ref(ref)
    blocker_repo, blocker_n = parse_ref(blocker_ref)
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


# Labels


def ensure_label(name, color=None, description=None, repo=None):
    """Create the label if the repo doesn't have it yet."""
    try:
        api(f"{repo_path(repo)}/labels/{quote(name, safe='')}")
    except subprocess.CalledProcessError as error:
        if "HTTP 404" not in (error.stderr or ""):
            raise
        label = fields(name=name, color=color, description=description)
        api(f"{repo_path(repo)}/labels", *label)


def add_label(ref, name):
    """Add a label to an issue or PR."""
    repo, n = parse_ref(ref)
    api(f"{repo_path(repo)}/issues/{n}/labels", "-f", f"labels[]={name}")


# Pull requests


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


def get_pr(number=None, repo=None, branch=None):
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
        get_pr(pr["number"], repo)
        for pr in api_list(f"{repo_path(repo)}/pulls?state=open&per_page=100")
        if n in closed_issues(pr["body"], pr["base"]["repo"]["full_name"])
    ]


def create_pr(title, body, base, head=None, draft=False, repo=None):
    head = head or git("branch", "--show-current")
    args = fields(title=title, body=body, base=base, head=head)
    pr = api(
        f"{repo_path(repo)}/pulls", *args, *(["-F", "draft=true"] if draft else [])
    )
    return {"number": pr["number"], "url": pr["html_url"]}


def edit_pr(number, title=None, body=None, base=None, repo=None):
    args = fields(title=title, body=body, base=base)
    api(f"{repo_path(repo)}/pulls/{number}", "-X", "PATCH", *args)


def mark_ready(number, repo=None):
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


# Comments


def pr_comments(number, repo=None):
    """A PR's conversation comments, without inline review comments."""
    return api_list(f"{repo_path(repo)}/issues/{number}/comments?per_page=100")


def get_comment(comment_id, repo=None):
    return api(f"{repo_path(repo)}/issues/comments/{comment_id}")


def edit_comment(comment_id, body, repo=None):
    path = f"{repo_path(repo)}/issues/comments/{comment_id}"
    api(path, "-X", "PATCH", *fields(body=body))


# Review threads


def commenter(login, is_bot):
    """A comment's author; REST logins of apps end in "[bot]", GraphQL's don't."""
    return {"login": login.removesuffix("[bot]"), "bot": is_bot} if login else None


def is_claude(who):
    return bool(who) and who["bot"] and who["login"] == "claude"


def thread(resolved, path, line, comments, last):
    """A review thread; `last` is its last reply's author, `comments` may stop short."""
    return {
        "resolved": resolved,
        "path": path,
        "line": line,
        "comments": comments,
        "last": last,
    }


def graphql_commenter(author):
    author = author or {}
    return commenter(author.get("login"), author.get("__typename") == "Bot")


def comment(comment_id, who, body):
    return {"id": comment_id, "author": who, "body": body}


def graphql_threads(number, repo):
    owner, name = repo.split("/", 1) if repo else ("{owner}", "{repo}")
    data = api(
        "graphql",
        "-F",
        f"owner={owner}",
        "-F",
        f"repo={name}",
        "-F",
        f"pr={number}",
        "-f",
        f"query={THREADS_QUERY}",
    )
    pr = data["data"]["repository"]["pullRequest"]
    if pr is None:
        raise OpsError(f"no PR #{number}")
    return [
        thread(
            t["isResolved"],
            t["path"],
            t["line"],
            [
                comment(c["databaseId"], graphql_commenter(c["author"]), c["body"])
                for c in t["comments"]["nodes"]
            ],
            graphql_commenter(t["lastComment"]["nodes"][-1]["author"])
            if t["lastComment"]["nodes"]
            else None,
        )
        for t in pr["reviewThreads"]["nodes"]
    ]


def cloud_threads(number, repo):
    path = f"{repo_path(repo)}/pulls/{number}"
    by_id = {c["id"]: c for c in api_list(f"{path}/comments?per_page=100")}
    threads = []
    for t in api(f"{path}/ccr/review_threads"):
        found = sorted(
            (by_id[i] for i in t["comment_ids"] if i in by_id),
            key=lambda c: (c["created_at"], c["id"]),
        )
        comments = [
            comment(
                c["id"],
                commenter(
                    (c["user"] or {}).get("login"),
                    (c["user"] or {}).get("type") == "Bot",
                ),
                c["body"],
            )
            for c in found
        ]
        last = comments[-1]["author"] if comments else None
        threads.append(thread(t["resolved"], t["path"], t["line"], comments, last))
    return threads


def threads_to_handle(threads):
    """Unresolved threads whose last reply isn't from Claude."""
    for t in threads:
        if t["resolved"] or not t["comments"]:
            continue
        if is_claude(t["last"]):
            continue
        last = t["last"] or {}
        yield {
            "path": t["path"],
            "line": t["line"],
            "last": {"author": last.get("login"), "bot": last.get("bot", False)},
            "comments": [
                {
                    "id": c["id"],
                    "author": (c["author"] or {}).get("login"),
                    "bot": bool(c["author"])
                    and c["author"]["bot"]
                    and not is_claude(c["author"]),
                    "body": c["body"],
                }
                for c in t["comments"]
            ],
        }


def review_threads(number, repo=None):
    """A PR's unresolved review threads whose last reply isn't from Claude."""
    fetch = cloud_threads if in_cloud() else graphql_threads
    return list(threads_to_handle(fetch(number, repo)))


def reply(number, comment_id, body, repo=None):
    """Reply in the review thread that starts with the comment."""
    path = f"{repo_path(repo)}/pulls/{number}/comments/{comment_id}/replies"
    api(path, *fields(body=body))


# CI


def commit_runs(sha, repo=None):
    out = gh("run", "list", "--commit", sha, "--json", "databaseId", *repo_flags(repo))
    return [run["databaseId"] for run in json.loads(out)]


def watch_checks(sha=None, repo=None):
    """Wait for a commit's CI runs to finish; each run's name and conclusion."""
    sha = sha or git("rev-parse", "HEAD")
    deadline = time.monotonic() + RUNS_WAIT_SECONDS
    while not (ids := commit_runs(sha, repo)) and time.monotonic() < deadline:
        time.sleep(RUNS_POLL_SECONDS)
    results = []
    for run_id in ids:
        args = [str(run_id), *repo_flags(repo)]
        gh("run", "watch", *args, timeout=None)
        run = json.loads(
            gh("run", "view", *args, "--json", "databaseId,name,status,conclusion")
        )
        if run["status"] != "completed":
            raise OpsError(f"CI run {run_id} is still {run['status']}")
        results.append(
            {
                "id": run["databaseId"],
                "name": run["name"],
                "conclusion": run["conclusion"],
            }
        )
    return results


def failed_log(run_id, repo=None):
    return gh(
        "run", "view", str(run_id), "--log-failed", *repo_flags(repo), timeout=None
    )


# Command line


def body_of(args):
    """The body text, or the body file's Path for gh to read."""
    return Path(args.body_file) if args.body_file else args.body


def command_of(error):
    """A failed command up to its first flag, without the field values after it."""
    return " ".join(takewhile(lambda arg: not arg.startswith("-"), error.cmd))


def checks_exit_code(results):
    if not results:
        raise OpsError("no CI runs found for the commit")
    conclusions = {r["conclusion"] for r in results}
    return 0 if conclusions <= PASSING and "success" in conclusions else 1


def parser():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)

    def command(name, help, func, output=None, exit_code=None):
        c = sub.add_parser(name, help=help)
        c.set_defaults(func=func, output=output, exit_code=exit_code)
        return c

    def add_repo(c):
        c.add_argument("--repo", help="owner/name; defaults to the checkout's repo")

    def add_ref(c):
        c.add_argument("ref", help="issue number, owner/repo#N, or URL")

    def add_body(c, required=False):
        body = c.add_mutually_exclusive_group(required=required)
        body.add_argument("--body")
        body.add_argument("--body-file")

    c = command(
        "issue", "print an issue with its comments", lambda a: get_issue(a.ref), "json"
    )
    add_ref(c)

    c = command(
        "create-issue",
        "create an issue; print its number and URL",
        lambda a: create_issue(a.title, body_of(a), a.repo),
        "json",
    )
    c.add_argument("--title", required=True)
    add_body(c, required=True)
    add_repo(c)

    c = command(
        "edit-issue",
        "change an issue's title or body",
        lambda a: edit_issue(a.ref, a.title, body_of(a)),
    )
    add_ref(c)
    c.add_argument("--title")
    add_body(c)

    c = command(
        "add-blocker",
        "record that an issue is blocked by another",
        lambda a: add_blocker(a.ref, a.blocker),
    )
    add_ref(c)
    c.add_argument("blocker", help="the blocking issue's reference")

    c = command(
        "blockers",
        "print an issue's open blockers",
        lambda a: open_blockers(a.ref),
        "json",
    )
    add_ref(c)

    c = command(
        "ensure-label",
        "create a label if the repo lacks it",
        lambda a: ensure_label(a.name, a.color, a.description, a.repo),
    )
    c.add_argument("name")
    c.add_argument("--color")
    c.add_argument("--description")
    add_repo(c)

    c = command(
        "add-label", "add a label to an issue or PR", lambda a: add_label(a.ref, a.name)
    )
    add_ref(c)
    c.add_argument("name")

    c = command(
        "pr",
        "print a PR, or a branch's open PR (null if none)",
        lambda a: get_pr(a.pr, a.repo, a.branch),
        "json",
    )
    c.add_argument("pr", type=int, nargs="?")
    c.add_argument("--branch", help="defaults to the current branch")
    add_repo(c)

    c = command(
        "issue-pr",
        "print the open PRs that close an issue",
        lambda a: issue_prs(a.ref),
        "json",
    )
    add_ref(c)

    c = command(
        "create-pr",
        "open a PR; print its number and URL",
        lambda a: create_pr(a.title, body_of(a), a.base, a.head, a.draft, a.repo),
        "json",
    )
    c.add_argument("--title", required=True)
    add_body(c, required=True)
    c.add_argument("--base", required=True)
    c.add_argument("--head", help="defaults to the current branch")
    c.add_argument("--draft", action="store_true")
    add_repo(c)

    c = command(
        "edit-pr",
        "change a PR's title, body, or base",
        lambda a: edit_pr(a.pr, a.title, body_of(a), a.base, a.repo),
    )
    c.add_argument("pr", type=int)
    c.add_argument("--title")
    add_body(c)
    c.add_argument("--base")
    add_repo(c)

    c = command(
        "ready", "mark a draft PR ready for review", lambda a: mark_ready(a.pr, a.repo)
    )
    c.add_argument("pr", type=int)
    add_repo(c)

    c = command(
        "threads",
        "print a PR's unresolved threads not last answered by Claude",
        lambda a: review_threads(a.pr, a.repo),
        "json",
    )
    c.add_argument("pr", type=int)
    add_repo(c)

    c = command(
        "reply",
        "reply in a review thread",
        lambda a: reply(a.pr, a.comment_id, body_of(a), a.repo),
    )
    c.add_argument("pr", type=int)
    c.add_argument("comment_id", type=int, help="the thread's first comment")
    add_body(c, required=True)
    add_repo(c)

    c = command(
        "watch-checks",
        "wait for a commit's CI runs; exit 1 if any failed or none succeeded",
        lambda a: watch_checks(a.sha, a.repo),
        "json",
        checks_exit_code,
    )
    c.add_argument("--sha", help="defaults to HEAD")
    add_repo(c)

    c = command(
        "failed-log",
        "print the failed steps' log of a CI run",
        lambda a: failed_log(a.run_id, a.repo),
        "text",
    )
    c.add_argument("run_id", type=int)
    add_repo(c)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = args.func(args)
        code = args.exit_code(result) if args.exit_code else 0
    except subprocess.CalledProcessError as error:
        sys.exit(
            f"`{command_of(error)}` failed with exit code {error.returncode}\n"
            f"{error.stderr or ''}"
        )
    except subprocess.TimeoutExpired as error:
        sys.exit(f"`{command_of(error)}` timed out after {error.timeout} seconds")
    except (OpsError, OSError) as error:
        sys.exit(str(error))
    except (ValueError, LookupError, TypeError) as error:
        sys.exit(f"unexpected response from GitHub: {error!r}")
    if args.output == "json":
        print(json.dumps(result))
    elif args.output == "text":
        sys.stdout.write(result)
    sys.exit(code)


if __name__ == "__main__":
    main()
