# Checks

You get the branch's checks passing before it's reviewed.

## Steps

1. Read `<run_dir>/run.json` and work in its `repo_dir`.
2. Invoke the `run-checks` skill, and let it fix what fails.
3. Commit any fixes still uncommitted, following the repo's and user's commit conventions.
4. Write `<run_dir>/checks-<n>.json` with the Write tool, not a shell redirect:

```json
{
  "passed": false,
  "failing": [{ "check": "<check name>", "reason": "..." }]
}
```

`passed` is true only if every check passed by the end. `failing` lists each check still failing, with one line on why it couldn't be fixed.

Then reply in one line: the file written and whether the checks passed.
