#!/usr/bin/env python3
"""Every GitHub call the skills make, behind one command.

Skills run it as a command (`github_ops.py <command> ...`, see `--help`); Python
scripts import the functions in `__all__`. The calls live in `_github/`. `repo` is
`owner/name`; leave it out to use the current checkout's repo. Issue references can
be a number, `owner/repo#N`, or a URL.
"""

import argparse
import json
import subprocess
import sys
from itertools import takewhile
from pathlib import Path

from _github import ci, issues, pulls, threads
from _github.client import OpsError
from _github.pulls import edit_comment, get_comment, mark_ready, pr_comments
from _github.threads import review_threads

__all__ = ["edit_comment", "get_comment", "mark_ready", "pr_comments", "review_threads"]


def body_of(args):
    """The body text, or the body file's Path for gh to read."""
    return Path(args.body_file) if args.body_file else args.body


def command_of(error):
    """A failed command up to its first flag, without the field values after it."""
    return " ".join(takewhile(lambda arg: not arg.startswith("-"), error.cmd))


def parser():
    """The command-line parser, one subcommand per operation."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)

    def command(name, help, func, output=None, exit_code=None):
        """A subcommand that runs func and prints its result as output says."""
        c = sub.add_parser(name, help=help)
        c.set_defaults(func=func, output=output, exit_code=exit_code)
        return c

    def add_repo(c):
        """Add the --repo option."""
        c.add_argument("--repo", help="owner/name; defaults to the checkout's repo")

    def add_ref(c):
        """Add the issue reference argument."""
        c.add_argument("ref", help="issue number, owner/repo#N, or URL")

    def add_body(c, required=False):
        """Add --body and --body-file, one of which may be required."""
        body = c.add_mutually_exclusive_group(required=required)
        body.add_argument("--body")
        body.add_argument("--body-file")

    c = command(
        "issue",
        "print an issue with its comments",
        lambda a: issues.get_issue(a.ref),
        "json",
    )
    add_ref(c)

    c = command(
        "create-issue",
        "create an issue; print its number and URL",
        lambda a: issues.create_issue(a.title, body_of(a), a.repo),
        "json",
    )
    c.add_argument("--title", required=True)
    add_body(c, required=True)
    add_repo(c)

    c = command(
        "edit-issue",
        "change an issue's title or body",
        lambda a: issues.edit_issue(a.ref, a.title, body_of(a)),
    )
    add_ref(c)
    c.add_argument("--title")
    add_body(c)

    c = command(
        "add-blocker",
        "record that an issue is blocked by another",
        lambda a: issues.add_blocker(a.ref, a.blocker),
    )
    add_ref(c)
    c.add_argument("blocker", help="the blocking issue's reference")

    c = command(
        "blockers",
        "print an issue's open blockers",
        lambda a: issues.open_blockers(a.ref),
        "json",
    )
    add_ref(c)

    c = command(
        "ensure-label",
        "create a label if the repo lacks it",
        lambda a: issues.ensure_label(a.name, a.color, a.description, a.repo),
    )
    c.add_argument("name")
    c.add_argument("--color")
    c.add_argument("--description")
    add_repo(c)

    c = command(
        "add-label",
        "add a label to an issue or PR",
        lambda a: issues.add_label(a.ref, a.name),
    )
    add_ref(c)
    c.add_argument("name")

    c = command(
        "pr",
        "print a PR, or a branch's open PR (null if none)",
        lambda a: pulls.get_pr(a.pr, a.repo, a.branch),
        "json",
    )
    c.add_argument("pr", type=int, nargs="?")
    c.add_argument("--branch", help="defaults to the current branch")
    add_repo(c)

    c = command(
        "issue-pr",
        "print the open PRs that close an issue",
        lambda a: pulls.issue_prs(a.ref),
        "json",
    )
    add_ref(c)

    c = command(
        "create-pr",
        "open a PR; print its number and URL",
        lambda a: pulls.create_pr(a.title, body_of(a), a.base, a.head, a.draft, a.repo),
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
        lambda a: pulls.edit_pr(a.pr, a.title, body_of(a), a.base, a.repo),
    )
    c.add_argument("pr", type=int)
    c.add_argument("--title")
    add_body(c)
    c.add_argument("--base")
    add_repo(c)

    c = command(
        "ready",
        "mark a draft PR ready for review",
        lambda a: pulls.mark_ready(a.pr, a.repo),
    )
    c.add_argument("pr", type=int)
    add_repo(c)

    c = command(
        "threads",
        "print a PR's unresolved threads not last answered by Claude",
        lambda a: threads.review_threads(a.pr, a.repo),
        "json",
    )
    c.add_argument("pr", type=int)
    add_repo(c)

    c = command(
        "reply",
        "reply in a review thread",
        lambda a: threads.reply(a.pr, a.comment_id, body_of(a), a.repo),
    )
    c.add_argument("pr", type=int)
    c.add_argument("comment_id", type=int, help="the thread's first comment")
    add_body(c, required=True)
    add_repo(c)

    c = command(
        "watch-checks",
        "wait for a commit's CI runs; exit 1 if any failed or none succeeded",
        lambda a: ci.watch_checks(a.sha, a.repo),
        "json",
        ci.checks_exit_code,
    )
    c.add_argument("--sha", help="defaults to HEAD")
    add_repo(c)

    c = command(
        "failed-log",
        "print the failed steps' log of a CI run",
        lambda a: ci.failed_log(a.run_id, a.repo),
        "text",
    )
    c.add_argument("run_id", type=int)
    add_repo(c)
    return p


def main(argv=None):
    """Run a command, print its result, and exit with its code."""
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
