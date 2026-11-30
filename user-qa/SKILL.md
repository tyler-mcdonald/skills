---
name: user-qa
description: Have the user test a UI change by hand and work through user feedback. Use when asked to QA a change with the user, or as the QA step of a workflow.
---

QA is a quick loop with the user: make fixes until they say pass, without running tests or checks in between. Once they pass, run the checks once.

1. Invoke `run` in the worktree to start the app.
2. Give the user a table to test, with one row per issue requirement and no other rows: `Test | What to check | Result`. Keep "What to check" very concise. End the message with `needs input: QA pass or fail` on its own line, then wait for their reply.
3. On feedback, make the fixes yourself, mark the rows they tested ✅ or ❌, then give the updated table and wait again.
4. On a pass, run the project's checks (tests, lint) and fix any failures, then stop the servers and reply "QA passed".
5. Update the issue
   - Invoke `write-issue` to draft the issue body changes for the decisions the user made during QA.
   - Show only the added and removed lines in a fenced `diff` block (e.g. `+ - <new bullet>`), not the whole body.
   - Ask the user to approve the update with the `AskUserQuestion` tool.
   - Once the user approves, update the issue body.
