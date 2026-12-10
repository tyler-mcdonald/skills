#!/usr/bin/env python3
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
import github_ops


def unhandled_threads(threads, bot):
    return [
        {"path": thread["path"], "line": thread["line"]}
        for thread in threads
        if thread["comments"][0]["bot"]
        and thread["comments"][0]["author"] == bot
        and not any(c["author"] == "claude" for c in thread["comments"])
    ]


if __name__ == "__main__":
    pr = int(sys.argv[1])
    bot = sys.argv[2].removesuffix("[bot]")
    repo = sys.argv[3] if len(sys.argv) > 3 else None
    json.dump(
        unhandled_threads(github_ops.review_threads(pr, repo=repo), bot), sys.stdout
    )
    print()
