---
name: open-pr
description: Open or update a branch's pull request. Use whenever opening a PR.
---

- After this skill's rules, apply any PR conventions in the repo's CLAUDE.md (e.g. allowed scopes). They take precedence where they're more specific.

## Steps

1. Find the PR
   - Look for the branch's open PR: `gh api "repos/{owner}/{repo}/pulls?head={owner}:{branch}&state=open"`. `<n>` is its `number`.

2. Update or Create
   - If it has one, set its title and body: `gh api -X PATCH repos/{owner}/{repo}/pulls/<n> -f title="<title>" -f body="<body>"`.
   - Otherwise create it ready for review, or as a draft if the caller asks (`-F draft=true`): `gh api repos/{owner}/{repo}/pulls -f title="<title>" -f head=<branch> -f base=<base> -f body="<body>"`. The base is the branch it's stacked on, if any, else the default branch.

3. Mark It Ready
   - Skip this if the caller asks for a draft or the PR is already ready.
   - `gh pr ready <n>`. If that fails with "GraphQL is not available", use `gh api -X POST repos/{owner}/{repo}/pulls/<n>/ccr/ready_for_review`.

## PR body

- The body is one sentence, two at most: what the PR does and why, starting with a present-tense verb (e.g. "Adds…", "Lets callers…"). Describe the new behavior, not what was wrong before; a fix or revert names the bug it addresses. No headings, lists, or test plan unless the user explicitly asks.
- Write it in plain English that someone new to the code can follow on a first read: full sentences, everyday words, no shorthand or jargon. Keep it short, but never at the cost of reading naturally.
- Omit how it works, what stays the same, edge cases, housekeeping like updated references or docs, and file, function, command, tool, model, or library names unless the change is about them.
- If the PR resolves an issue, end the body with `Closes #<issue number>` on its own line.

## PR title

PRs are squash-merged into a single commit, so the title follows Conventional Commits: `type(scope): summary`, with `!` after the type/scope for breaking changes. The scope is optional. Keep titles to 50 characters or fewer. For the types, see the `conventional-commits` skill.

Write the summary from what the branch actually changed, at a very high level. Use the linked issue as a reference point for intent, but don't copy its title — the squashed commit should record what landed, which can differ from how the issue was framed.

Judge what changed from the diff against the base branch (`git diff <base>...HEAD`), not the commit log. Commits from already squash-merged branches can still appear in the log even though their changes have already landed.
