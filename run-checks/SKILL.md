---
name: run-checks
description: Run a branch's checks and fix what fails, in CI if the repo has it, otherwise locally. Use only when a skill's step tells you to invoke it.
---

## Steps

1. Find CI
   - Check whether the repo's GitHub workflows run its checks on PRs.
   - If they don't, go to "Run Locally".

2. Push the Branch
   - Commit and `git push -u origin HEAD`.
   - If the branch has no PR, open one with the `open-pr` skill.

3. Watch CI
   - Run `gh pr checks <pr> --watch` with a 5-minute Bash timeout.
   - If every check passes, stop here.
   - If it times out, see why with `gh pr checks <pr> --json name,state`:
     - Any failed: go to "Fix Failures".
     - Any `IN_PROGRESS`: keep watching.
     - Only queued or not started: go to "Run Locally", then report which checks are still pending in CI.

4. Fix Failures
   - Read the failed check's log with `gh run view <run id> --log-failed`.
   - If the failure is outside the branch's changes (a workflow, secret, or infrastructure problem), stop and report the failing check and its log.
   - Otherwise fix it, commit, push, and go to "Watch CI".

## Run Locally

Run lint, typecheck, and only the tests for the changed files, by passing those files to the repo's test command (e.g. `vitest related <files>`, `pytest <test files>`). Don't run the full test suite; CI runs it.

The full suite is slow and bogs down the local machine, so keep local runs to what the change needs and let CI catch the rest.
