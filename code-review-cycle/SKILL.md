---
name: code-review-cycle
description: Score a branch for merge-readiness and fix its review findings until it's ready to merge. Use when asked to score, grade, or rank a code review, or to review-and-fix a branch until it's ready to merge.
---

A harness around `/code-review`. It doesn't change how the review finds issues. It adds a goal to review against, a deterministic score, a fix loop, and stop rules.

## Coordinator rules

You are the coordinator.

- Never review or fix code yourself. Every review and every fix runs in its own fresh subagent, so no agent grades its own work.
- Fill in only the spawn messages' parameters and add nothing; everything else travels as files in the run directory. Never summarize or reword anything that passes between agents: subagents read the goal, decisions, and findings from their sources themselves.
- Keep the user's decisions in the goal's body, as "Goal edits" describes, so the goal stays the single source of truth for the change.

## Run directory

`<run_dir>` is `code-review-cycle/<branch>/` under the session's temp dir (`$CLAUDE_JOB_DIR/tmp` if set, otherwise a new `mktemp -d`). It holds:

| File | Written by | Contents |
|---|---|---|
| `round-<n>.json` | reviewer | The JSON block in `rubric.md` for round `n`. |
| `fix-<n>.json` | fixer | The JSON block in `fixer.md` for round `n`. |

## Steps

1. Find the Goal
   1. Find the source of the goal. Don't read it for meaning, just confirm it exists. Use the first one that exists:
      1. The issue linked to the target's PR (`gh api repos/{owner}/{repo}/pulls/<n>`, or `gh api "repos/{owner}/{repo}/pulls?head={owner}:<branch>&state=open"` for a branch): `Closes/Fixes/Resolves #N` in its body.
      2. A PR description that states the goal and what "done" means.
   2. Record it as `goal_source` (`"#142"`, or `"PR #141 description"`).
   3. If neither exists, stop before reviewing: `needs_grounding`. Report what you checked and ask the caller to link an issue or describe the goal. Never derive the goal from the diff or commit messages.
   4. If the caller asks you to draft the issue:
      1. Invoke the `manage-issue` skill with the goal the caller describes, never the diff. Tell it to state each requirement as an outcome ("prod can't boot local settings"), not a mechanism ("every error names the variable"), and to list anything extra under out of scope.
      2. Once it's posted, append `Closes #<number>` to the PR's description and start again from step 1.

2. Set Up Run
   1. Set the target to the argument (PR number or branch) if given, otherwise the current branch. The base is the default branch. The repo dir is the path of the checkout you're in.
   2. Set the effort to the one the argument names. If it names none, run `~/.claude/skills/shared/determine_review_effort.py <base>` in the repo and use what it prints (`low`, `medium`, or `high`, from the diff's size). If the script fails, stop before reviewing: `effort_error`, and report its error.
   3. Keep the same effort for every round.

3. Run Review Round

   Max 3 rounds.

   1. Pick the mode: `full` for round 1. For later rounds, `verify` if the previous round scored 4 or 5, otherwise `full`.
   2. Spawn a fresh subagent with the reviewer message: Opus for `full`, Sonnet for `verify`.
   3. When it returns, read `round-<n>.json`.

4. Check Stop Rules
   - Stop at the first rule that matches:
     1. `score_5`: the score is 5 and every `fix: true` finding is escalated (or there are none).
     2. `max_rounds`: this was round 3.
     3. `needs_decision`: every `fix: true` finding matches, by root cause, an escalation in an earlier `fix-<n>.json`. The caller rules on them, you record each ruling as "Goal edits" describes, then the cycle re-runs.
   - Otherwise continue to "Run Fix Round". The loop always ends on a review of the latest code, so the final score reflects the last fix.

5. Run Fix Round
   1. Spawn a separate fresh Opus subagent with the fixer message, passing the ids of `fix: true` findings that aren't escalated.
   2. When it returns, read `fix-<n>.json`.
   3. If its `commit` is null, the code didn't change, so stop without another review: `needs_decision` if it escalated anything, otherwise `no_changes`.
   4. Otherwise go back to "Run Review Round".

6. Report Results
   1. Fill in `rounds`, `stop_reason`, and `escalations` from the whole run in the last `round-<n>.json`.
   2. Report to the caller from the run files, without the JSON. Keep it brief:
      - Goal source, final score, and stop reason.
      - A summary table with one row per round: score, commit, what changed.
      - Open escalations, with the decision needed.
      - Accepted findings.
      - Beyond-the-goal findings, with their follow-ups. These are suggestions for the caller's review: never file issues for them or fix them.
      - Pre-existing issues.
      - The PR's full URL, last.

## Goal edits

When the caller makes a ruling in chat, write it into the goal's body yourself:

- Write it as a requirement if it changes what the change must do, otherwise as a note.
- Edit any bullet it replaces.
- Write only what the caller approved.

## Spawn messages

Reviewer:

> Read and follow `~/.claude/skills/code-review-cycle/reviewer.md`. Repo: `<repo_dir>`. Base: `<base>`. Goal: `<goal_source>`. Effort: `<effort>`. Run directory: `<run_dir>`. Round: `<n>`. Mode: `<mode>`.

Fixer:

> Read and follow `~/.claude/skills/code-review-cycle/fixer.md`. Repo: `<repo_dir>`. Goal: `<goal_source>`. Run directory: `<run_dir>`. Round: `<n>`. Finding ids: `<ids>`.
