---
name: router
description: Route a new chat's first message to the right workflow. Use on the first message of every chat.
---

## Resolve the repo

If the prompt requires a repo, take the first that matches:

1. An issue or PR URL, or `owner/repo#N`, in the message.
2. A project named in the message that matches a local checkout of a repo.
3. The current directory's repo.

If none match, ask which repo. Work from that repo's local checkout.

## Routes

Resolve the repo, pick the one route below that fits the first message, say it in one line, then follow it.

If the message has a GitHub issue, rename the session to its `title` from `ghx issue <issue>`: get the session ID from `get_session` with no ID, then call `set_session_title` with that ID as `session_id`.

### Bug

A new bug report or bug fix.

Invoke `plan-issue`, then add the `bug` label to the issue: `ghx add-label <ref> bug`.

### Plan an issue

A new idea or proposal, or a request to plan an issue.

Invoke `plan-issue`.

### Implement an issue

The change has a GitHub issue.

- If the issue has sub-issues (`ghx sub-issues <ref>`), use the first one that isn't in progress (has no open PR in `ghx issue-pr <ref>`).
- Invoke `orchestrator` with the issue.

### Run a PR

"run" with a PR URL.

Invoke `run` to run the app locally from that PR's branch.

### Dependency update

Bump a dependency or fix an audit (pip-audit, npm audit, an advisory).

Invoke `manage-dependencies`.

### Direct change

A code change with no GitHub issue.

1. Setup
   - Invoke `setup-worktree` with a short title for the change.
   - Stay in that worktree for every step.

2. Implement
   - Invoke `implement-change` with the request, against the default branch.
   - Return the PR URL.

### Question or chat

A one-off question.

Just answer.
