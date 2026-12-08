#!/usr/bin/env python3
import json
import re
import subprocess
import sys
import time
from pathlib import Path

BOTS = [
    {
        "config": ".coderabbit.yaml",
        "login": "coderabbitai[bot]",
        "box": "Trigger review",
        "done": "<!-- walkthrough_end -->",
    },
]

SET_ISSUE_STATUS = Path(__file__).parent / "../set-issue-status/set_issue_status.py"
BOX_TIMEOUT_SECONDS = 2 * 60
BOX_POLL_SECONDS = 10
REVIEW_TIMEOUT_SECONDS = 15 * 60
REVIEW_POLL_SECONDS = 60
GH_TIMEOUT_SECONDS = 30
SET_STATUS_TIMEOUT_SECONDS = 120


def gh(*args):
    """Stdout of a gh command; raises if it fails or hangs."""
    return subprocess.run(
        ["gh", *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=GH_TIMEOUT_SECONDS,
    ).stdout


def repo_root():
    """Top level of the git checkout the script is run from."""
    out = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return Path(out.strip())


def pick_bot(root):
    """First bot in BOTS whose config exists in the repo root, or None."""
    return next((bot for bot in BOTS if (root / bot["config"]).exists()), None)


def tick(body, label):
    """Body with the unticked `label` box ticked, or None if it has none."""
    box = re.compile(
        rf"^([>\s]*[-*] )\[ \](?=\s*(?:<!--.*?-->\s*)?{re.escape(label)}\s*$)",
        re.MULTILINE,
    )
    ticked, count = box.subn(r"\1[x]", body, count=1)
    return ticked if count else None


def find_box(comments, bot):
    """(comment id, ticked body) of the bot's first comment with an unticked box."""
    for comment in comments:
        if (comment.get("user") or {}).get("login") != bot["login"]:
            continue
        ticked = tick(comment["body"], bot["box"])
        if ticked is not None:
            return comment["id"], ticked
    return None


def fetch_comments(pr, repo):
    """All of the PR's conversation comments, excluding inline review comments."""
    path = f"repos/{repo}/issues/{pr}/comments"
    out = gh("api", "--paginate", path, "--jq", ".[]")
    return [json.loads(line) for line in out.splitlines() if line]


def fetch_comment(repo, comment_id):
    """Current state of one PR conversation comment."""
    return json.loads(gh("api", f"repos/{repo}/issues/comments/{comment_id}"))


def poll(check, timeout, interval):
    """Run check until it returns truthy or timeout passes; None on timeout."""
    deadline = time.monotonic() + timeout
    checked = False
    while True:
        try:
            result = check()
        except (
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
            ValueError,
        ) as error:
            stderr = getattr(error, "stderr", "") or ""
            if not checked:
                sys.exit(f"{error}\n{stderr}")
            print(error, stderr, sep="\n", file=sys.stderr)
        else:
            checked = True
            if result:
                return result
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        time.sleep(min(interval, remaining))


def trigger(pr, repo, bot):
    """Tick the bot's trigger box and return the ticked comment's id."""
    found = poll(
        lambda: find_box(fetch_comments(pr, repo), bot),
        BOX_TIMEOUT_SECONDS,
        BOX_POLL_SECONDS,
    )
    if found is None:
        sys.exit(f"no {bot['box']!r} box found in {bot['login']}'s comments")
    comment_id, body = found
    path = f"repos/{repo}/issues/comments/{comment_id}"
    gh("api", "-X", "PATCH", path, "-f", f"body={body}")
    return comment_id


def review_done(repo, comment_id, bot):
    """Whether the ticked comment now holds the bot's done marker."""
    return bot["done"] in fetch_comment(repo, comment_id)["body"]


def set_in_review(issue_url):
    """Set the issue to In review, keeping stdout free for the script's result."""
    result = subprocess.run(
        [sys.executable, str(SET_ISSUE_STATUS), issue_url, "In review"],
        check=True,
        capture_output=True,
        text=True,
        timeout=SET_STATUS_TIMEOUT_SECONDS,
    )
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    if result.stdout:
        print(result.stdout, end="", file=sys.stderr)


def trigger_bot_review(pr, issue_url, repo, root):
    """Trigger the bot, mark the PR and issue for review, and wait for the result."""
    bot = pick_bot(root)
    if bot is None:
        gh("pr", "ready", pr, "-R", repo)
        set_in_review(issue_url)
        return "none"
    comment_id = trigger(pr, repo, bot)
    gh("pr", "ready", pr, "-R", repo)
    set_in_review(issue_url)
    done = poll(
        lambda: review_done(repo, comment_id, bot),
        REVIEW_TIMEOUT_SECONDS,
        REVIEW_POLL_SECONDS,
    )
    return f"{bot['login']} {'done' if done else 'timeout'}"


def main(argv):
    """Print the review result, or exit with the failed command's error."""
    if len(argv) != 4:
        sys.exit("usage: trigger_bot_review.py <pr> <issue url> <owner>/<repo>")
    try:
        print(trigger_bot_review(argv[1], argv[2], argv[3], repo_root()))
    except subprocess.CalledProcessError as error:
        sys.exit(f"{error}\n{error.stderr or ''}")
    except subprocess.TimeoutExpired as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main(sys.argv)
