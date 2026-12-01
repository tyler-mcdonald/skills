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

1. Fetch `origin`, then set the base and goal:
   - PR argument: work on its branch, in the worktree that already has it, else invoke `setup-worktree` and run `gh pr checkout <pr>`. The base is the PR's base branch. The goal is its linked issue (`closingIssuesReferences`), else its description.
   - Otherwise: the base is the argument, else the default branch. The goal is the issue or request you were given.
2. Read the goal, including an issue's comments.
3. Spawn one Sonnet subagent with the reviewer message. `<skills dir>` is the parent of this skill's base directory. Never review the diff yourself instead.
4. For each finding, check its citation and decide: apply it, or reject it with a reason. Reject findings that conflict with the goal or with another finding.
5. If you applied any:
   1. Invoke `run-checks`.
   2. Fix failures you caused.
   3. Commit, then `git push -u origin HEAD` (never force-push).
6. Reply with each check and whether it ran, the commit you pushed or "no changes", then one line per finding: applied, or rejected and why.

## Reviewer message

> For each check under `Checks` in `<skills dir>/refine-diff/SKILL.md`, follow its `Reviewer message` in `<skills dir>/<check>/SKILL.md` against `origin/<base>` in `<worktree path>`, filling in its placeholders from this diff. Skip a check with nothing to review. Don't edit files. Reply with each check's name, then its findings, "none", or "skipped".
