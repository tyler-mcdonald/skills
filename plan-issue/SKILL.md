---
name: plan-issue
description: Plan a GitHub issue and write the plan into it, without implementing it. Use when an issue needs planning (asked for or no requirements), to put a plan agreed in chat into an issue, or to split an issue into sub-issues.
---

Takes a GitHub issue to an agreed plan recorded on the issue. A separate agent implements it from there.

## Steps

1. Get the issue
   - If there is one, fetch it and its comments (`gh api repos/<owner>/<repo>/issues/<n>` and `gh api --paginate repos/<owner>/<repo>/issues/<n>/comments`; a bare number uses `{owner}/{repo}`) and confirm its number and title with the user in one line.
   - If there isn't, **Write it** creates it.

2. Agree on a plan

   If the user explicitly approved a plan in this chat, use it as the draft and start at the stress test. Loose agreement (e.g. "sounds good") isn't approval: show the plan and ask the user to approve it first in the same message, not with the `AskUserQuestion` tool.

   1. Explore the repo's local checkout, read-only (no worktree, no file changes), enough to see how this area is built: relevant files, patterns, conventions.
   2. Draft a concrete plan and present it.
   3. Spawn a fresh **Stress test** subagent given only the plan and the repo path.
   4. Answer its questions: look up facts yourself and ask the user only about decisions. Revise the plan or push back with reasoning. If its questions are still open, send them back to it for another round.

3. Scope it
   1. Split the plan into one issue per part that can ship on its own (e.g. a backend config change and a frontend behavior change). Keep parts together only when one can't work without the other.
      - When the issues are related, put them under one parent issue as its sub-issues, rather than having them mention each other.
   2. Prefer a preparatory refactor when restructuring the code first would make the feature cleaner or easier to maintain. Make each behavior-preserving refactor its own issue, blocking the feature.
   3. Put to-dos outside the code, such as rollout steps or setting a secret, in their own issue for the user to do.
   4. Present your recommendation for the user's approval.

4. Write it
   - Write the plan into the issue with the `manage-issue` skill. When splitting, move the requirements into the sub-issues and leave the parent with only the overview and shared context.

5. Label it planned
   - If the repo has no `planned` label (`gh api repos/{owner}/{repo}/labels/planned` returns 404), create it: `gh api repos/{owner}/{repo}/labels -f name=planned -f color=fdf8e4 -f description="Planned and ready to work"`.
   - Add it to every issue written in **Write it**, including new sub-issues: `gh api repos/{owner}/{repo}/issues/<n>/labels -f "labels[]=planned"`.

6. Report and stop
   - Give the issue URL.
   - Don't implement, branch, commit, or open a PR, even if the plan is small.

## Subagents

### Stress test

- Model: Sonnet.
- Reads the code and systems the plan touches.
- Raises questions about the plan's assumptions and gaps that would change the requirements or need the user's decision.
- Asks whether there's a simpler way to meet the goal.
- Asks whether restructuring existing code first would make the change simpler or easier to maintain.
- Flags hard-to-reverse choices (such as data model, public APIs, new dependencies) and departures from the repo's existing patterns.
- Flags anything beyond the goal, and parts that could ship as their own issue.
- Answers what the code or docs can answer itself, and raises only decisions and what it couldn't answer.
- Skips implementation details.
- No questions is a valid answer.

## Rules

- If a `gh` command fails, show the exact error instead of retrying blindly or guessing a workaround.
