# Inputs

Shared by the reviewer and the fixer.

## What to read

Read these yourself. Don't rely on anyone's summary of them.

- **Run settings**: `<run_dir>/run.json`. Work in its `repo_dir`.
- **Goal**: the source `goal_source` names.
  - Issue: `~/.claude/skills/shared/github_ops.py issue <n>`
  - PR description: the `body` from `~/.claude/skills/shared/github_ops.py pr <n>`
- **User's decisions**: the requirements and notes in the goal's body (the issue body, or the PR description when the goal has no issue).

## Running checks

To run the checks, invoke the `run-checks` skill.
