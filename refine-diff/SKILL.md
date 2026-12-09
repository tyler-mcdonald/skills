---
name: refine-diff
description: Run a set of checks on a diff and apply the findings worth making. Use when asked to refine a diff or a PR.
---

`<ops>` is `~/.claude/skills/shared/github_ops.py`, which runs every GitHub command.

Checks only report. You decide on every finding and make the changes.

## Checks

- `review-clean-code`
- `review-code-organization`
- `review-component-state`
- `review-duplication`

To add a check, add a skill with a `Reviewer message` that reports findings with citations, and list it here.

## Steps

1. Set Base and Goal
   - Fetch `origin`.
   - With a PR argument:
     - Work on its branch, in the worktree that already has it. Otherwise:
       1. Invoke `setup-worktree`.
       2. `git fetch origin pull/<pr>/head`, then `git switch -c <head> FETCH_HEAD`, where `<head>` is the `head` from `<ops> pr <pr>`.
     - The base is the PR's base branch.
     - The goal is the issue it closes (`closes` from `<ops> pr <pr>`), else its description.
   - Otherwise:
     - The base is the argument, else the default branch.
     - The goal is the issue or request you were given.
   - Read the goal, including an issue's comments.

2. Run the Reviewer
   - Fill in the Reviewer message's placeholders: `<checks>` from `Checks`, and `<skills dir>` as the parent of this skill's base directory.
   - Spawn one Sonnet subagent with it.
   - Don't review the diff yourself.

3. Judge Each Finding
   - Check each finding's citation.
   - Apply it, or reject it with a reason.
   - Reject findings that conflict with the goal or with another finding.

4. Verify and Push
   - If you applied none, go to "Report Results".
   - Commit.
   - Invoke `run-checks`.
   - `git push -u origin HEAD` (never force-push).

5. Report Results
   - Reply with each check and whether it ran, the commit you pushed or "no changes", then one line per finding: applied, or rejected and why.

## Reviewer message

> Run these checks on `git diff origin/<base>...HEAD` in `<worktree path>`: `<checks>`. For each, follow the `Reviewer message` in `<skills dir>/<check>/SKILL.md`, filling in its `<files>` or `<components>` from the diff. Skip a check with nothing to review. Reply with each check's name, then its findings, "none", or "skipped".
