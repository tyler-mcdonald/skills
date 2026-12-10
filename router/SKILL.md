---
name: router
description: Route a new chat's first message to the right workflow. Use on the first message of every chat.
---

## Routes

[Resolve the repo](#resolve-the-repo), pick one route from the first message, say it in one line, then follow its section:

| Route | When |
| --- | --- |
| [Bug](#bug) | A new bug report or bug fix |
| [Plan an issue](#plan-an-issue) | A new idea or proposal, or a request to plan an issue |
| [Implement an issue](#implement-an-issue) | The change has a GitHub issue |
| [Run a PR](#run-a-pr) | "run" with a PR URL |
| [Dependency update](#dependency-update) | Bump a dependency or fix an audit (pip-audit, npm audit, an advisory) |
| [Direct change](#direct-change) | A code change with no GitHub issue |
| [Question or chat](#question-or-chat) | A one-off question |

## Resolve the repo

If the prompt requires a repo, take the first that matches:

1. An issue or PR URL, or `owner/repo#N`, in the message.
2. A project named in the message that matches a local checkout of a repo.
3. The current directory's repo.

If none match, ask which repo. Work from that repo's local checkout.

## Bug

Invoke `plan-issue`, then add the `bug` label to the issue.

## Plan an issue

Invoke `plan-issue`.

## Implement an issue

Invoke `orchestrator`.

## Run a PR

Invoke `run` to run the app locally from that PR's branch.

## Dependency update

Invoke `manage-dependencies`.

## Direct change

1. Setup
   - Invoke `setup-worktree` with a short title for the change.
   - Stay in that worktree for every step.

2. Implement
   - Invoke `implement-change` with the request, against the default branch.
   - Return the PR URL.

## Question or chat

Just answer.
