---
name: refine-diff
description: Run a set of checks on a diff and apply the findings worth making. Use when asked to refine a diff or a PR.
---

Checks only report. You decide on every finding and make the changes.

## Checks

- `review-clean-code`
- `review-component-state`
- `review-duplication`

To add a check, add a skill with a `Reviewer message` that reports findings with citations, and list it here.

## Steps

1. Set Base And Goal
   - Fetch `origin`.
   - With a PR argument:
     - Work on its branch, in the worktree that already has it, else invoke `setup-worktree` and run `gh pr checkout <pr>`.
     - The base is the PR's base branch.
     - The goal is its linked issue (`closingIssuesReferences`), else its description.
   - Otherwise:
     - The base is the argument, else the default branch.
     - The goal is the issue or request you were given.
   - Read the goal, including an issue's comments.

2. Run The Reviewer
   - Spawn one Sonnet subagent with the Reviewer message. `<skills dir>` is the parent of this skill's base directory.
   - Don't review the diff yourself.

3. Judge Each Finding
   - Check each finding's citation.
   - Apply it, or reject it with a reason.
   - Reject findings that conflict with the goal or with another finding.

4. Verify And Push
   - If you applied none, go to "Report Results".
   - Invoke `run-checks`.
   - Fix failures you caused.
   - Commit.
   - `git push -u origin HEAD` (never force-push).

5. Report Results
   - Reply with each check and whether it ran, the commit you pushed or "no changes", then one line per finding: applied, or rejected and why.

## Reviewer message

> For each check under `Checks` in `<skills dir>/refine-diff/SKILL.md`, follow its `Reviewer message` in `<skills dir>/<check>/SKILL.md` against `origin/<base>` in `<worktree path>`, filling in its placeholders from this diff. Skip a check with nothing to review. Don't edit files. Reply with each check's name, then its findings, "none", or "skipped".
