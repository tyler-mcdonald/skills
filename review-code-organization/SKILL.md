---
name: review-code-organization
description: Review a diff for modular, maintainable, extensible code organization. Use when asked to review code organization.
---

## Steps

1. List the source files changed in `origin/<base>...HEAD`. Base is the argument, else the default branch. None: reply "none" and stop.
2. Spawn a Sonnet subagent with the reviewer message.
3. Reply with its findings, unchanged, or "none".

## Reviewer message

> Review how the code this branch adds or changes in `<files>` (diff against `origin/<base>`, in `<worktree path>`) is organized, against the rules below. Read the surrounding modules to see where things belong.
>
> - Each module has one reason to change.
> - New code lives in the feature or layer that owns it.
> - No reaching into another module's internals, and no circular dependencies.
> - A file this diff makes noticeably harder to follow gets split.
> - No abstractions for needs that don't exist yet.
>
> Don't edit files. For each finding, reply with the file and line, what to change, and the rule it breaks. If there's nothing to change, reply "none".
