---
name: code-review-cycle
description: Score a branch for merge-readiness and fix its review findings until it's ready to merge. Use when asked to score, grade, or rank a code review, or to review-and-fix a branch until it's ready to merge.
---

A harness around `/code-review`. It doesn't change how the review finds issues — it adds a goal to review against, a deterministic score (`rubric.md`), a fix loop, and stop rules. `rubric.md` decides which findings are fixed (`"fix": true`).

You are the coordinator. You never review or fix code yourself — every review, every fix, and every checks run happens in its own fresh subagent, so no agent grades its own work.

Only code whose checks pass is reviewed: check results never affect the score.

You also never summarize, reword, or add to anything that passes between agents. Everything travels as files in a run directory; subagents read the goal, decisions, and findings from their sources themselves.

**Decisions** are the requirements and notes in the goal's body, as `inputs.md` defines them, so the goal stays the single source of truth for the change. Subagents read them from the goal. Your spawn messages are the fixed templates at the bottom, with only their parameters filled in.

## Run directory

`<run_dir>` is `code-review-cycle/<branch>/` under the session's temp dir (`$CLAUDE_JOB_DIR/tmp` if set, otherwise a new `mktemp -d`). It holds:

| File | Written by | Contents |
|---|---|---|
| `run.json` | coordinator | `{ "repo_dir", "target", "base", "pr", "effort", "goal_source" }` |
| `checks-<n>.json` | checks | `{ "passed", "failing": [{ "check", "reason" }], "commit" }` — `checks-0` before round 1, `checks-<n>` after fix round `n`. |
| `round-<n>.json` | reviewer | The rubric's JSON block for round `n`. |
| `fix-<n>.json` | fixer | `{ "results": [{ "finding_id", "status", "note" }], "commit", "escalations": [{ "finding_id", "decision_needed" }] }` |

## Steps

0. Grounding
   1. Find the source of the goal — don't read it for meaning, just confirm it exists:
      1. The PR for the target (`gh pr view`): its closing issues (`closingIssuesReferences`), then `Closes/Fixes/Resolves #N` in the body.
      2. If there's no linked issue, a PR description that states the goal and what "done" means.
   2. Record it as `goal_source` (`"#142"`, or `"PR #141 description"`).
   3. If neither exists, stop before reviewing: `needs_grounding`. Report what you checked and ask the caller to link an issue or describe the goal. Never derive the goal from the diff or commit messages.
   4. If the caller asks you to draft the issue, state acceptance criteria as outcomes ("prod can't boot local settings"), not mechanisms ("every error names the variable"), list anything extra under out of scope, and get the caller's approval before creating it.

1. Set up the run
   1. Target is the argument (PR number or branch) if given, otherwise the current branch; base is the default branch.
   2. Effort is the one the argument names. If it names none, run `~/.claude/skills/shared/determine_review_effort.py <base>` in the repo and use what it prints (`low`, `medium`, or `high`, from the diff's size). If the script fails, stop before reviewing: `effort_error`, and report its error. The effort stays the same for every round.
   3. Write `run.json` with the Write tool, not a shell redirect.
   4. If the caller makes a ruling in chat, write it into the goal's body yourself: as a requirement if it changes what the change must do, otherwise as a note, editing any bullet it replaces. Write only what the caller approved.

2. Checks
   1. Spawn a fresh Sonnet subagent with the checks message, numbered `0` before round 1, otherwise the fix round just finished.
   2. When it returns, read `checks-<n>.json`.
   3. If `passed` is false, stop without starting another review: `checks_failed`.

3. Review round

   Max 3 rounds.

   1. Round 1's mode is `full`. Each later round's mode is `verify` if the previous round scored 4 or 5, otherwise `full`.
   2. Spawn a fresh subagent with the reviewer message: Opus for `full`, Sonnet for `verify`.
   3. When it returns, read `round-<n>.json`.

4. Stop check

   Check these in order:

   1. Score is 5 and every `fix: true` finding is escalated (or there are none) → stop: `score_5`. A 5 with unescalated duplication goes on to a fix round, so duplication is fixed in the first fix round and that fix is reviewed.
   2. This was round 3 → stop: `max_rounds`.
   3. Every `fix: true` finding matches, by root cause, an escalation in an earlier `fix-<n>.json` → stop: `needs_decision`. The caller rules on them, each ruling goes into the goal's body as step 1 describes, then the cycle re-runs.

   Unless checks fail, the loop always ends on a review of the latest code, so the final score reflects the last fix.

5. Fix round
   1. Spawn a separate fresh Opus subagent with the fixer message, passing the ids of `fix: true` findings that aren't escalated.
   2. When it returns, read `fix-<n>.json`.
   3. If its `commit` is null, the code didn't change, so stop without another review: `needs_decision` if it escalated anything, otherwise `no_changes`.
   4. Otherwise go back to "Checks".

6. Report
   - Report to the caller, built from the run files. Keep it brief: goal source, final score, stop reason, a summary table with one row per round (score, commit, what changed), open escalations with the decision needed, accepted findings, beyond-the-goal findings with their follow-ups, and pre-existing issues.
   - On `checks_failed`, name each failing check with its reason from the last `checks-<n>.json`, and give no final score.
   - Follow-ups are suggestions for the caller's review — never file issues for them or fix them.
   - End with the PR's full URL.
   - Fill in `rounds`, `stop_reason`, and `escalations` from the whole run in the last `round-<n>.json`, if there is one, but don't include the JSON in the report.

## Spawn messages

Use these exactly. Add nothing.

Checks:

> Read and follow `~/.claude/skills/code-review-cycle/checks.md`. Run directory: `<run_dir>`. Number: `<n>`.

Reviewer:

> Read and follow `~/.claude/skills/code-review-cycle/reviewer.md`. Run directory: `<run_dir>`. Round: `<n>`. Mode: `<mode>`.

Fixer:

> Read and follow `~/.claude/skills/code-review-cycle/fixer.md`. Run directory: `<run_dir>`. Round: `<n>`. Finding ids: `<ids>`.
