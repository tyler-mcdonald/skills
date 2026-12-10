#!/usr/bin/env python3
"""Every GitHub call the skills make, behind one command.

Skills run it as a command (`github_ops.py <command> ...`, see `--help`); Python
scripts import the functions in `__all__`. The calls live in `_github/`. `repo` is
`owner/name`; leave it out to use the current checkout's repo. Issue references can
be a number, `owner/repo#N`, or a URL.
"""

import argparse
import inspect
import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from itertools import takewhile
from pathlib import Path

from _github import ci, issues, pulls, threads
from _github.client import OpsError
from _github.pulls import edit_comment, get_comment, mark_ready, pr_comments
from _github.threads import review_threads

__all__ = ["edit_comment", "get_comment", "mark_ready", "pr_comments", "review_threads"]


def arg(*names, **options):
    """An argument, as add_argument takes it."""
    return names, options


REPO = arg("--repo", help="owner/name; defaults to the checkout's repo")
REF = arg("ref", help="issue number, owner/repo#N, or URL")
PR = arg("number", metavar="pr", type=int)
TITLE = arg("--title")
REQUIRED_TITLE = arg("--title", required=True)


@dataclass(frozen=True)
class Command:
    """A subcommand: the function it runs, its arguments, and how it prints."""

    func: Callable
    help: str
    args: tuple = ()
    body: str | None = None
    output: str | None = None
    exit_code: Callable | None = None


COMMANDS = {
    "issue": Command(
        issues.get_issue, "print an issue with its comments", (REF,), output="json"
    ),
    "create-issue": Command(
        issues.create_issue,
        "create an issue; print its number and URL",
        (REQUIRED_TITLE, REPO),
        body="required",
        output="json",
    ),
    "edit-issue": Command(
        issues.edit_issue,
        "change an issue's title or body",
        (REF, TITLE),
        body="optional",
    ),
    "add-blocker": Command(
        issues.add_blocker,
        "record that an issue is blocked by another",
        (REF, arg("blocker_ref", metavar="blocker", help="the blocking issue")),
    ),
    "blockers": Command(
        issues.open_blockers, "print an issue's open blockers", (REF,), output="json"
    ),
    "ensure-label": Command(
        issues.ensure_label,
        "create a label if the repo lacks it",
        (arg("name"), arg("--color"), arg("--description"), REPO),
    ),
    "add-label": Command(
        issues.add_label, "add a label to an issue or PR", (REF, arg("name"))
    ),
    "pr": Command(
        pulls.get_pr,
        "print a PR, or a branch's open PR (null if none)",
        (
            arg("number", metavar="pr", type=int, nargs="?"),
            arg("--branch", help="defaults to the current branch"),
            REPO,
        ),
        output="json",
    ),
    "issue-pr": Command(
        pulls.issue_prs, "print the open PRs that close an issue", (REF,), output="json"
    ),
    "create-pr": Command(
        pulls.create_pr,
        "open a PR; print its number and URL",
        (
            REQUIRED_TITLE,
            arg("--base", required=True),
            arg("--head", help="defaults to the current branch"),
            arg("--draft", action="store_true"),
            REPO,
        ),
        body="required",
        output="json",
    ),
    "edit-pr": Command(
        pulls.edit_pr,
        "change a PR's title, body, or base",
        (PR, TITLE, arg("--base"), REPO),
        body="optional",
    ),
    "ready": Command(pulls.mark_ready, "mark a draft PR ready for review", (PR, REPO)),
    "threads": Command(
        threads.review_threads,
        "print a PR's unresolved threads not last answered by Claude",
        (PR, REPO),
        output="json",
    ),
    "reply": Command(
        threads.reply,
        "reply in a review thread",
        (PR, arg("comment_id", type=int, help="the thread's first comment"), REPO),
        body="required",
    ),
    "watch-checks": Command(
        ci.watch_checks,
        "wait for a commit's CI runs; exit 1 if any failed or none succeeded",
        (arg("--sha", help="defaults to HEAD"), REPO),
        output="json",
        exit_code=ci.checks_exit_code,
    ),
    "failed-log": Command(
        ci.failed_log,
        "print the failed steps' log of a CI run",
        (arg("run_id", type=int), REPO),
        output="text",
    ),
}


def parser():
    """The command-line parser, one subcommand per entry in COMMANDS."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    for name, command in COMMANDS.items():
        c = sub.add_parser(name, help=command.help)
        for names, options in command.args:
            c.add_argument(*names, **options)
        if command.body:
            body = c.add_mutually_exclusive_group(required=command.body == "required")
            body.add_argument("--body")
            body.add_argument("--body-file")
    return p


def call(command, args):
    """Run the command's function with the parsed arguments it takes."""
    values = vars(args)
    if command.body:
        values["body"] = Path(args.body_file) if args.body_file else args.body
    params = inspect.signature(command.func).parameters
    return command.func(**{k: v for k, v in values.items() if k in params})


def command_of(error):
    """A failed command up to its first flag, without the field values after it."""
    return " ".join(takewhile(lambda arg: not arg.startswith("-"), error.cmd))


def main(argv=None):
    """Run a command, print its result, and exit with its code."""
    args = parser().parse_args(argv)
    command = COMMANDS[args.command]
    try:
        result = call(command, args)
        code = command.exit_code(result) if command.exit_code else 0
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
    if command.output == "json":
        print(json.dumps(result))
    elif command.output == "text":
        sys.stdout.write(result)
    sys.exit(code)


if __name__ == "__main__":
    main()
