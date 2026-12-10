---
name: implement-change
description: Implement an issue or requested change in the current worktree and open its PR. Use when asked to implement an issue or make a change.
---

`<ops>` is `~/.claude/skills/shared/github_ops.py`, which runs every GitHub command.

## Steps

1. Read the Goal
   - For an issue, read it with its comments (`<ops> issue <ref>`), and any linked or parent issues and docs. Together they are the plan.

2. Make the Change
   - Commit preparatory refactors as separate `refactor:` commits before the feature commits.
   - Never force-push. To pick up changes from the base branch, invoke `sync-branch`.

3. Open the PR
   - Commit, push, and open the PR against the base branch with `open-pr`, linked to the issue if there is one.
   - Invoke `run-checks`.
   - Reply with the PR URL.
