#!/usr/bin/env python3
import sys

from bot_review import poll
from unhandled_bot_threads import fetch_threads, unhandled_bot_threads

POLL_SECONDS = 60
TIMEOUT_SECONDS = 35 * 60


def await_threads_handled(pr, bot, repo):
    """Wait until no bot thread is unhandled; "done" or "timeout"."""
    done = poll(
        lambda: not unhandled_bot_threads(fetch_threads(pr, repo), bot),
        TIMEOUT_SECONDS,
        POLL_SECONDS,
    )
    return "done" if done else "timeout"


if __name__ == "__main__":
    pr = sys.argv[1]
    bot = sys.argv[2].removesuffix("[bot]")
    repo = sys.argv[3] if len(sys.argv) > 3 else ""
    print(await_threads_handled(pr, bot, repo))
