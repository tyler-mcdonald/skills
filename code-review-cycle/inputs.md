# Inputs

Shared by the reviewer and the fixer. Read these yourself — don't rely on anyone's summary of them:

- `<run_dir>/run.json` — the run's settings. Work in its `repo_dir`.
- The goal: if `goal_source` is an issue, `gh issue view <n> --json title,body,comments`; if it's a PR description, `gh pr view <target>`.
- The user's decisions: the requirements and notes in the goal's body (the issue body, or the PR description when the goal has no issue).

To run the checks, invoke the `run-checks` skill.
