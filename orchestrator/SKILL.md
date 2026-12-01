---
name: orchestrator
description: Take a GitHub issue to a ready-for-review PR, hands-off. Use when asked to run the orchestrator on an issue.
model: sonnet
---

## Steps

1. Setup
   - Invoke `start-issue` with the issue reference.
   - If it reports a blocker that's still in progress, stop here and raise it to the user.
   - Stay in that worktree for every step.

2. Implement
   1. Spawn an Opus dev subagent with the dev message.
   2. Wait for the PR URL.

3. QA
   1. Skip this unless the change affects something a person can see or use in the app's UI. Backend or API-only changes (even ones that change API behavior), docs, config, tests, and internal refactors don't count.
   2. Otherwise invoke `user-qa` in the worktree and wait for it to finish, then commit and `git push` any fixes.

4. Finish
   1. Spawn a fresh Sonnet subagent with the finish message.
   2. Wait for its reply, then give its report as yours.

## Finish steps

1. Determine Review Effort
   1. Run `~/.claude/skills/shared/determine_review_effort.py <base>`, where `<base>` is the PR's base branch.
   2. If it fails, stop here and report its error.

2. Refine
   1. Skip this if the effort is `low`.
   2. Spawn a fresh Sonnet subagent with the refine message.
   3. Wait for its reply.

3. Review
   1. Invoke `code-review-cycle` with the PR number and the effort.
   2. If it stops without a final score of 4 or 5, stop here and leave the PR as a draft.
   3. Otherwise continue to Sync — its report is not the end of your run.

4. Sync
   1. `git fetch origin && git merge --no-edit origin/<target>`, where target is the PR's base branch.
   2. Resolve any conflicts, keeping the intent of both sides, then `git commit --no-edit`.

5. Split
   1. Invoke `split-pr` with the PR number.

6. Bot review
   1. `git push` (never force-push).
   2. Invoke `run-checks`.
   3. Run the bot review in the background and wait for it to exit.
   4. If it prints `none`, go to Report. If it prints `<bot login> done`, continue with that login. Otherwise stop here.

7. Handle bot review

   One pass only — don't re-trigger the bot or CI.

   1. Run the thread check. If it prints `[]`, go to Report.
   2. Invoke `handle-pr-review` with the PR number, handling only `<bot login>`'s threads.

8. Report
   - Keep it brief: where it stopped and why, or the final score, plus any refine findings applied and rejected, any split PRs' full URLs, the bot outcome, the CI outcome, and the PR's full URL.

## Thread check

```sh
<skill dir>/unhandled_bot_threads.py <pr> "<bot login>" <owner>/<repo>
```

`<skill dir>` is this skill's base directory. Prints a JSON array of the unresolved review threads the bot opened that have no reply from Claude; `[]` means there are none. `<bot login>` is the login the bot review printed.

If it exits non-zero or prints anything other than a JSON array, the check failed, which is not an empty result: stop there.

## Bot review

```sh
<skill dir>/bot_review.py <pr> <issue url> <owner>/<repo>
```

Picks the review bot from the `BOTS` table in the script by its config in the repo root, ticks the "Trigger review" box in the bot's comment, marks the PR ready, and sets the issue to In review. With no matching bot it still marks the PR ready and sets In review, and prints `none`. Otherwise it prints `<bot login> done` once the ticked comment holds the bot's done marker, or `<bot login> timeout` after 15 minutes. Exits non-zero if no box appears within 2 minutes or the first check of a wait fails; later failed checks are retried. It can outlast a foreground Bash call, so always run it with `run_in_background`.

## Spawn messages

Finish:

> Read `<skill dir>/SKILL.md` and run its Finish steps for PR `<pr>` on `<issue url>`, base branch `<base branch>`. Work in `<worktree path>`. Reply with the Report.

Refine:

> Invoke `refine-diff` with base `<target>`, where target is PR `<pr>`'s base branch, and goal `<issue url>`. Work in `<worktree path>`.

Dev:

> Implement `<issue url>`. Read the issue and its comments (`gh issue view <url> --json title,body,comments`), plus any linked or parent issues — together with any docs they link, they are the plan. Work in `<worktree path>`. Never force-push; to pick up changes from the base branch, merge it instead of rebasing. Commit preparatory refactors as separate commits before the feature commits. When all the code is written, commit, `git push -u origin <branch>`, and open the PR as a draft against `<base branch>` with the `open-pr` skill, linked to the issue, then invoke `run-checks`. Reply with the PR URL.
