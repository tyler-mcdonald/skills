---
name: run-checks
description: Run a branch's checks and fix what fails, in CI if the repo has it, otherwise locally. Use only when a skill's step tells you to invoke it.
---

`<ops>` is `~/.claude/skills/shared/github_ops.py`, which runs every GitHub command.

## Steps

1. Find CI
   - Check whether the repo's GitHub workflows run its checks on PRs.
   - If they don't, go to "Run Locally".

2. Push the Branch
   - Commit and `git push -u origin HEAD`.
   - If the branch has no PR, open one with the `open-pr` skill.

3. Watch CI
   - Run `<ops> watch-checks` in the background and wait for it to finish. It prints each run's conclusion and exits non-zero if any failed or none succeeded.
   - If every check passes, stop here.
   - If it found no runs, or none succeeded but none failed, stop and report its output: there's no failed run to fix.

4. Fix Failures
   - Read the failed run's log with `<ops> failed-log <run id>`.
   - If the failure is outside the branch's changes (a workflow, secret, or infrastructure problem), stop and report the failing check and its log.
   - Otherwise fix it, commit, push, and go to "Watch CI".

## Run Locally

Run lint, typecheck, and only the tests for the changed files, by passing those files to the repo's test command (e.g. `vitest related <files>`, `pytest <test files>`). Don't run the full test suite; CI runs it.

The full suite is slow and bogs down the local machine, so keep local runs to what the change needs and let CI catch the rest.
