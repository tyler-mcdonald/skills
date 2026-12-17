#!/usr/bin/env python3
"""Every GitHub call the skills make, behind one command.

Skills run it as a command (`ghx <command> ...`, see `--help`); Python
scripts import the functions in `__all__`. The calls live in `_github/`. `repo` is
`owner/name`; leave it out to use the current checkout's repo. Issue references can
be a number, `owner/repo#N`, or a URL.

Each command's arguments come from its function's signature: positional parameters
are positional arguments, keyword-only ones are `--options` (required without a
default, a flag when the default is False), and `body` takes `--body` or
`--body-file`. A function annotated `-> None` prints nothing, `-> str` prints text,
and any other prints JSON.
"""

import argparse
import inspect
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

COMMANDS = {
    "issue": issues.get_issue,
    "create-issue": issues.create_issue,
    "edit-issue": issues.edit_issue,
    "add-blocker": issues.add_blocker,
    "blockers": issues.open_blockers,
    "add-sub-issue": issues.add_sub_issue,
    "sub-issues": issues.sub_issues,
    "ensure-label": issues.ensure_label,
    "add-label": issues.add_label,
    "pr": pulls.get_pr,
    "issue-pr": pulls.issue_prs,
    "create-pr": pulls.create_pr,
    "edit-pr": pulls.edit_pr,
    "ready": pulls.mark_ready,
    "threads": threads.review_threads,
    "reply": threads.reply,
    "watch-checks": ci.watch_checks,
    "failed-log": ci.failed_log,
}
EXIT_CODES = {"watch-checks": ci.checks_exit_code}


def add_parameter(command, param):
    """Add a function parameter to a subcommand as the module docstring describes."""
    required = param.default is param.empty
    kind = int if param.annotation in (int, int | None) else None
    if param.name == "body":
        body = command.add_mutually_exclusive_group(required=required)
        body.add_argument("--body")
        body.add_argument("--body-file")
    elif param.kind is not param.KEYWORD_ONLY:
        command.add_argument(param.name, nargs=None if required else "?", type=kind)
    elif param.default is False:
        command.add_argument(f"--{param.name}", action="store_true")
    else:
        flag = f"--{param.name.replace('_', '-')}"
        command.add_argument(flag, required=required, type=kind)


def parser():
    """The command-line parser, one subcommand per entry in COMMANDS."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    for name, func in COMMANDS.items():
        command = sub.add_parser(name, help=inspect.getdoc(func).split("\n")[0])
        for param in inspect.signature(func).parameters.values():
            add_parameter(command, param)
    return p


def call(func, args):
    """Run func with the parsed arguments it takes."""
    values = vars(args)
    if values.get("body_file"):
        values["body"] = Path(values["body_file"])
    params = inspect.signature(func).parameters
    return func(**{k: v for k, v in values.items() if k in params})


def command_of(error):
    """A failed command up to its first flag, without the field values after it."""
    return " ".join(takewhile(lambda arg: not arg.startswith("-"), error.cmd))


def main(argv=None):
    """Run a command, print its result, and exit with its code."""
    args = parser().parse_args(argv)
    func = COMMANDS[args.command]
    exit_code = EXIT_CODES.get(args.command)
    try:
        result = call(func, args)
        code = exit_code(result) if exit_code else 0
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
    returns = inspect.signature(func).return_annotation
    if returns is str:
        sys.stdout.write(result)
    elif returns is not None:
        print(json.dumps(result))
    sys.exit(code)


if __name__ == "__main__":
    main()
