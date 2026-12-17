#!/usr/bin/env python3
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
import github_ops

BOTS = [
    {
        "config": ".coderabbit.yaml",
        "login": "coderabbitai[bot]",
        "box": "Trigger review",
        "done": "<!-- walkthrough_end -->",
    },
]

BOX_TIMEOUT_SECONDS = 2 * 60
BOX_POLL_SECONDS = 10
REVIEW_TIMEOUT_SECONDS = 15 * 60
REVIEW_POLL_SECONDS = 60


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
        lambda: find_box(github_ops.pr_comments(pr, repo), bot),
        BOX_TIMEOUT_SECONDS,
        BOX_POLL_SECONDS,
    )
    if found is None:
        bodies = [
            comment["body"]
            for comment in github_ops.pr_comments(pr, repo)
            if (comment.get("user") or {}).get("login") == bot["login"]
        ]
        sys.exit(
            f"no {bot['box']!r} box found in {bot['login']}'s comments:\n\n"
            + "\n\n---\n\n".join(bodies)
        )
    comment_id, body = found
    github_ops.edit_comment(comment_id, body, repo)
    return comment_id


def review_done(repo, comment_id, bot):
    """Whether the ticked comment now holds the bot's done marker."""
    return bot["done"] in github_ops.get_comment(comment_id, repo)["body"]


def trigger_bot_review(pr, repo, root):
    """Trigger the bot, mark the PR ready for review, and wait for the result."""
    bot = pick_bot(root)
    if bot is None:
        github_ops.mark_ready(pr, repo=repo)
        return "none"
    comment_id = trigger(pr, repo, bot)
    github_ops.mark_ready(pr, repo=repo)
    done = poll(
        lambda: review_done(repo, comment_id, bot),
        REVIEW_TIMEOUT_SECONDS,
        REVIEW_POLL_SECONDS,
    )
    return f"{bot['login']} {'done' if done else 'timeout'}"


def main(argv):
    """Print the review result, or exit with the failed command's error."""
    if len(argv) != 3:
        sys.exit("usage: trigger_bot_review.py <pr> <owner>/<repo>")
    try:
        print(trigger_bot_review(argv[1], argv[2], repo_root()))
    except subprocess.CalledProcessError as error:
        sys.exit(f"{error}\n{error.stderr or ''}")
    except subprocess.TimeoutExpired as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main(sys.argv)
