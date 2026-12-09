---
name: start-issue
description: Set up a GitHub issue for work and open its draft PR. Use before working on an issue, or when asked to start one or set up its worktree.
---

`<ops>` is `~/.claude/skills/shared/github_ops.py`, which runs every GitHub command.

1. Fetch the issue from the args: `<ops> issue <ref>`. `<n>` is its `number` and `<repo>` its `repo`. If it fails, stop and surface the exact error.
2. Find its open blockers with `<ops> blockers <ref>`. For each, find its branch on origin, in order:
   1. The `head` of each of its open PRs, from `<ops> issue-pr <blocker url>`.
   2. A branch named after its title.

   Skip blockers with no branch yet. A blocker is still in progress if its branch has no open PR, or its PR's `changed_files` is `0`: stop and report it. If one blocker branch contains all the others (or it's the only one), stack on it. Stop and ask the user what to stack on only if a blocker is in another repo, a blocker has more than one branch, or the blocker branches diverge.
3. Invoke `setup-worktree` with the issue title.
4. If there's a branch to stack on, `git fetch origin <branch>` and `git merge --no-edit origin/<branch>` (never rebase). That branch is the base; otherwise the base is the default branch. If the fetch or merge fails, stop and surface the exact error.
5. Open a draft PR so the board shows the issue in progress. Skip this if `<ops> pr --repo <repo>` already prints one.
   1. `git commit --allow-empty -m "Start #<n>"`, then `git push -u origin HEAD`.
   2. `<ops> create-pr --title "<issue title>" --body "Closes #<n>" --base <base> --draft --repo <repo>`. `open-pr` rewrites the title and body later.
6. Return the issue number, title, URL, branch, base branch, worktree path, and PR URL.
