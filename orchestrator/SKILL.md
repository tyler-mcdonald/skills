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
   2. Invoke `refine-diff` with the PR's base branch and goal `<issue url>`.

3. Review
   1. Invoke `code-review-cycle` with the PR number and the effort.
   2. If it stops without a final score of 4 or 5, stop here and leave the PR as a draft.
   3. Otherwise continue to Sync — its report is not the end of your run.

4. Sync
   1. Invoke `sync-branch` with the PR's base branch.
   2. If it reports `Needs Decision` or `Failed`, stop here.

5. Split
   1. Invoke `split-pr` with the PR number.

6. Bot Review
   1. `git push` (never force-push).
   2. Invoke `run-checks`.
   3. Invoke `bot-review` with the PR number and `<issue url>`.

7. Report
   - Keep it brief: where it stopped and why, or the final score, plus any refine findings applied and rejected, any split PRs' full URLs, the bot review's outcome, the CI outcome, and the PR's full URL.

## Spawn messages

`<skill dir>` is this skill's base directory.

Finish:

> Read `<skill dir>/SKILL.md` and run its Finish steps for PR `<pr>` on `<issue url>`, base branch `<base branch>`. Work in `<worktree path>`. Reply with the Report.

Dev:

> Implement `<issue url>`. Read the issue and its comments (`gh issue view <url> --json title,body,comments`), plus any linked or parent issues — together with any docs they link, they are the plan. Work in `<worktree path>`. Never force-push; to pick up changes from the base branch, merge it instead of rebasing. Commit preparatory refactors as separate commits before the feature commits. When all the code is written, commit, `git push -u origin <branch>`, and open the PR as a draft against `<base branch>` with the `open-pr` skill, linked to the issue, then invoke `run-checks`. Reply with the PR URL.
