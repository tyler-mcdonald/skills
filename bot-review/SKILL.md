---
name: bot-review
description: Trigger an external bot to review a PR, then handle its findings. Use when asked to run a bot review on a PR.
---

`<skill dir>` is this skill's base directory.

## Steps

1. Run the Bot
   1. Run `<skill dir>/trigger_bot_review.py <pr> <owner>/<repo>` in the background and wait for it to exit. It marks the PR ready, triggers the repo's review bot, and waits for the review.
   2. If it prints `none`, reply `none` and stop. If it prints `<bot login> done`, continue with that login. If it exits with `no '<box>' box found`, read the bot's comments in its output, tell the user what's blocking the review, and stop. Otherwise reply with its output and stop.

2. Check Threads
   1. Run `<skill dir>/check_threads.py <pr> "<bot login>" <owner>/<repo>`. It prints a JSON array of the bot's unresolved threads that have no reply from Claude.
   2. If it exits non-zero or prints anything other than a JSON array, reply with its output and stop.
   3. If it prints `[]`, reply `<bot login>: no threads` and stop.

3. Handle Threads
   - Invoke `handle-pr-review` with the PR number, handling only `<bot login>`'s threads.
   - One pass only: don't re-trigger the bot or CI.
   - Reply with the bot login and its report.
