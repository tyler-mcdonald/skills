---
name: start-issue
description: Set up a GitHub issue for work and open its draft PR. Use before working on an issue, or when asked to start one or set up its worktree.
---

1. Parse the issue reference from the args (bare number, full URL, or `owner/repo#N`). A bare number uses `{owner}/{repo}` as `<owner>/<repo>`.
2. Fetch it: `gh api repos/<owner>/<repo>/issues/<n>`. If `gh` fails or the issue doesn't exist, stop and surface the exact error.
3. Find its open blockers: `gh api repos/<owner>/<repo>/issues/<n>/dependencies/blocked_by`, keeping only open ones. For each, find its branch on origin, in order:
   1. Its open PR's head branch (`.head.ref`): the PR in `gh api --paginate "repos/<owner>/<repo>/pulls?state=open&per_page=100"` whose body has `Closes`, `Fixes`, or `Resolves` followed by exactly `#<blocker n>`.
   2. A branch named after its title.

   Skip blockers with no branch yet. A blocker is still in progress if its branch has no open PR, or its PR changes no files (`gh api repos/<owner>/<repo>/pulls/<pr> --jq .changed_files` is `0`): stop and report it. If one blocker branch contains all the others (or it's the only one), stack on it. Stop and ask the user what to stack on only if a blocker is in another repo, a blocker has more than one branch, or the blocker branches diverge.
4. Invoke `setup-worktree` with the issue title.
5. If there's a branch to stack on, `git fetch origin <branch>` and `git merge --no-edit origin/<branch>` (never rebase). That branch is the base; otherwise the base is the default branch. If the fetch or merge fails, stop and surface the exact error.
6. Open a draft PR so the board shows the issue in progress. Skip this if the branch already has an open PR (`gh api "repos/<owner>/<repo>/pulls?head=<owner>:<branch>&state=open"`).
   1. `git commit --allow-empty -m "Start #<n>"`, then `git push -u origin HEAD`.
   2. `gh api repos/<owner>/<repo>/pulls -f title="<issue title>" -f head=<branch> -f base=<base> -f body="Closes #<n>" -F draft=true`. `open-pr` rewrites the title and body later.
7. Return the issue number, title, URL, branch, base branch, worktree path, and PR URL.
