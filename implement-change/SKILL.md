---
name: implement-change
description: Implement an issue or requested change in the current worktree and open its PR. Use when asked to implement an issue or make a change.
---

## Steps

1. Read the Goal
   - For an issue, read it and its comments (`gh issue view <url> --json title,body,comments`), plus any linked or parent issues. Together with any docs they link, they are the plan.

2. Make the Change
   - Make only the refactors the plan calls for or the change can't work without, and commit them before the feature commits.
   - List any other refactor that would help in your reply instead of making it.
   - Never force-push. To pick up changes from the base branch, merge it instead of rebasing.

3. Open the PR
   1. Commit and `git push -u origin HEAD`.
   2. Open the PR against the base branch with the `open-pr` skill, linked to the issue if there is one, and as a draft if asked.
   3. Invoke `run-checks`.
   4. Reply with the PR URL and any refactors you listed.
