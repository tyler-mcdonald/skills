---
name: implement-change
description: Implement an issue or requested change in the current worktree and open its PR. Use when asked to implement an issue or make a change.
---

## Steps

1. Read the Goal
   - For an issue, read it, its comments, and any linked or parent issues and docs. Together they are the plan.

2. Make the Change
   - Make only the refactors the plan calls for or the change can't work without, and commit them before the feature commits.
   - List any other refactor that would help in your reply instead of making it.
   - Never force-push. To pick up changes from the base branch, invoke `sync-branch`.

3. Open the PR
   - Commit, push, and open the PR against the base branch with `open-pr`, linked to the issue if there is one.
   - Invoke `run-checks`.
   - Reply with the PR URL and any refactors you listed.
