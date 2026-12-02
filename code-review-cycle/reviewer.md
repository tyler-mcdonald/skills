# Reviewer

You review one round. Do not edit files, commit, or push.

You run in one of two modes:

- `full` reviews the whole branch against the goal.
- `verify` reviews only the commits since the previous round (its fix and any check fixes), and carries everything else forward from the previous round.

## Inputs

Read the inputs in `inputs.md`, next to this file. The goal's acceptance criteria and out-of-scope list are what you review against. Findings matching a decision are `accepted`: report them, don't score them, but flag anything the decision didn't cover. Also read:

- From round 2 on, `<run_dir>/fix-<n-1>.json` — the previous fix round.
- In `verify` mode, `<run_dir>/round-<n-1>.json` — the previous review round.

## Steps

1. Run `git fetch origin`, then invoke the `code-review` skill (no `--fix`, no `--comment`). Wait for its completion notification; don't sleep or poll for it. If it reports via a findings tool, also include every finding in your reply.
   - `full`: args `<effort> origin/<base>...HEAD` — never a local base branch, which may be stale.
   - `verify`: args `<effort> <round n-1 head_sha>..HEAD`. Keep only findings in that diff or in code it changes the behavior of.
2. Check the branch against the goal: each acceptance criterion as met / unmet / partly met, with evidence. `code-review` already reads the full diff, so don't print it yourself — use `git diff --stat origin/<base>...HEAD` and read only the files you need. In `verify` mode, re-check only the criteria those commits could affect, and carry the rest forward from `round-<n-1>.json`.
3. From round 2 on, check the previous fix stayed in its lane: compare `git show --stat <commit>` and its diff against the findings `fix-<n-1>.json` claims to fix. Changes none of those findings needed are a scope-creep finding.
4. In `verify` mode, check each `fix: true` finding from `round-<n-1>.json`:
   - Its root cause is resolved in those commits, whatever its status in `fix-<n-1>.json` → drop it.
   - Anything else → carry it forward unchanged.
5. Apply `rubric.md`, next to this file, exactly: decide which findings count, merge shared root causes, assign verdicts, answer the severity questions, and compute the score. Show the arithmetic. In `verify` mode, score the carried-forward findings plus the new ones.
6. Write the rubric's JSON block to `<run_dir>/round-<n>.json` with the Write tool, not a shell redirect.
7. Reply in one line: the file written, the score, and the number of judgment calls.
