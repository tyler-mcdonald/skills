"""CI runs: waiting for a commit's runs and reading failed logs."""

import json
import time

from .client import OpsError, gh, git, repo_flags

RUNS_WAIT_SECONDS = 2 * 60
RUNS_POLL_SECONDS = 15
PASSING = {"success", "skipped", "neutral"}


def commit_runs(sha, repo=None):
    """IDs of a commit's CI runs."""
    out = gh("run", "list", "--commit", sha, "--json", "databaseId", *repo_flags(repo))
    return [run["databaseId"] for run in json.loads(out)]


def watch_checks(*, sha=None, repo=None):
    """Wait for a commit's CI runs to finish; each run's name and conclusion."""
    sha = sha or git("rev-parse", "HEAD")
    deadline = time.monotonic() + RUNS_WAIT_SECONDS
    while not (ids := commit_runs(sha, repo)) and time.monotonic() < deadline:
        time.sleep(RUNS_POLL_SECONDS)
    results = []
    for run_id in ids:
        args = [str(run_id), *repo_flags(repo)]
        gh("run", "watch", *args, timeout=None)
        run = json.loads(
            gh("run", "view", *args, "--json", "databaseId,name,status,conclusion")
        )
        if run["status"] != "completed":
            raise OpsError(f"CI run {run_id} is still {run['status']}")
        results.append(
            {
                "id": run["databaseId"],
                "name": run["name"],
                "conclusion": run["conclusion"],
            }
        )
    return results


def checks_exit_code(results):
    """0 if every run passed and one succeeded, else 1; raises if there were none."""
    if not results:
        raise OpsError("no CI runs found for the commit")
    conclusions = {r["conclusion"] for r in results}
    return 0 if conclusions <= PASSING and "success" in conclusions else 1


def failed_log(run_id: int, *, repo=None) -> str:
    """The log of a CI run's failed steps."""
    return gh(
        "run", "view", str(run_id), "--log-failed", *repo_flags(repo), timeout=None
    )
