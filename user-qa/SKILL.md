---
name: user-qa
description: Have the user test a UI change by hand and work through user feedback. Use when asked to QA a change with the user, or as the QA step of a workflow.
---

QA is a quick loop with the user: make fixes until they say pass, without running tests or checks in between.

## Steps

1. Start the app
   - Invoke `run` in the worktree.

2. Give the table
   - Make a table with one row per issue requirement and no other rows: `Test | What to check | Result`.
   - Keep "What to check" very concise.
   - End the message with `needs input: QA pass or fail` on its own line, then wait for their reply.

3. Fix
   - On feedback, make the fixes yourself.
   - Mark the rows they tested ✅ or ❌.
   - Repeat Give the table with the updated rows.

4. Finish
   - On a pass, run the project's checks (tests, lint) and fix any failures.
   - Stop the servers and reply "QA passed".

5. Update the issue
   - Invoke `write-issue` to draft the issue body changes for the decisions the user made during QA.
   - Show only the added and removed lines in a fenced `diff` block (e.g. `+ - <new bullet>`), not the whole body.
   - Ask the user to approve the update in the same message, not with the `AskUserQuestion` tool.
   - Once the user approves, update the issue body.
