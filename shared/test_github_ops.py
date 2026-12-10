import importlib.util
import json
import os
import unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location(
    "github_ops", Path(__file__).with_name("github_ops.py")
)
ops = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ops)


def thread(*authors, resolved=False):
    return {
        "resolved": resolved,
        "path": "a.py",
        "line": 3,
        "comments": [
            {"id": i, "author": a, "body": f"comment {i}"}
            for i, a in enumerate(authors)
        ],
        "last": authors[-1] if authors else None,
    }


def pr(number, body="", repo="o/r"):
    return {
        "number": number,
        "html_url": f"https://github.com/{repo}/pull/{number}",
        "title": f"PR {number}",
        "body": body,
        "draft": False,
        "base": {"ref": "main", "repo": {"full_name": repo}},
        "head": {"ref": f"branch-{number}"},
        "changed_files": 1,
    }


BOT = {"login": "coderabbitai", "bot": True}
CLAUDE = {"login": "claude", "bot": True}
PERSON = {"login": "tyler", "bot": False}


class ParseRefTest(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(ops.parse_ref("12"), (None, 12))
        self.assertEqual(ops.parse_ref("#12"), (None, 12))
        self.assertEqual(ops.parse_ref("o/r#12"), ("o/r", 12))
        self.assertEqual(ops.parse_ref("https://github.com/o/r/issues/12"), ("o/r", 12))
        self.assertEqual(ops.parse_ref("https://github.com/o/r/pull/12"), ("o/r", 12))
        self.assertEqual(
            ops.parse_ref("https://github.com/o/r/pull/12/files#r1"), ("o/r", 12)
        )

    def test_rejects_other_text(self):
        for ref in (
            "abc",
            "o/r12",
            "https://example.com/docs/github.com/o/r/issues/12",
            "https://github.com/o/r/issues/12x",
        ):
            with self.assertRaises(ops.OpsError):
                ops.parse_ref(ref)


class ClosedIssuesTest(unittest.TestCase):
    def test_keywords(self):
        body = "Adds it.\n\nCloses #1, fixes #2 and Resolved #3. See #4."
        self.assertEqual(ops.closed_issues(body, "o/r"), [1, 2, 3])

    def test_exact_number(self):
        self.assertEqual(ops.closed_issues("Closes #123", "o/r"), [123])
        self.assertEqual(ops.closed_issues(None, "o/r"), [])

    def test_colon_repo_and_url_forms(self):
        body = (
            "Closes: #1\nFixes O/R#2\n"
            "Resolves https://github.com/o/r/issues/3\n"
            "Closes x/y#4\nFixes https://github.com/x/y/issues/5"
        )
        self.assertEqual(ops.closed_issues(body, "o/r"), [1, 2, 3])


class ThreadsToHandleTest(unittest.TestCase):
    def handle(self, *threads):
        return [ops.thread_output(t) for t in threads if ops.needs_reply(t)]

    def test_keeps_thread_last_answered_by_someone_else(self):
        [result] = self.handle(thread(BOT, PERSON))
        self.assertEqual(result["last"], {"author": "tyler", "bot": False})
        self.assertEqual(
            [(c["author"], c["bot"]) for c in result["comments"]],
            [("coderabbitai", True), ("tyler", False)],
        )

    def test_skips_resolved_claude_last_and_empty(self):
        self.assertEqual(
            self.handle(thread(BOT, resolved=True), thread(BOT, CLAUDE), thread()), []
        )

    def test_deleted_author(self):
        [result] = self.handle(thread(None))
        self.assertEqual(result["comments"][0]["author"], None)

    def test_strips_bot_suffix(self):
        self.assertEqual(ops.commenter("claude[bot]", True), CLAUDE)

    def test_uses_last_author_past_fetched_comments(self):
        cut_short = dict(thread(BOT, PERSON), last=CLAUDE)
        self.assertEqual(self.handle(cut_short), [])


class GetPrTest(unittest.TestCase):
    def test_finds_branch_pr(self):
        with mock.patch.object(ops, "api", side_effect=[[pr(7)], pr(7)]) as api:
            self.assertEqual(ops.get_pr(repo="o/r", branch="feat/x")["number"], 7)
        self.assertEqual(
            api.call_args_list[0].args[0],
            "repos/o/r/pulls?head=o:feat%2Fx&state=open",
        )
        self.assertEqual(api.call_args_list[1].args[0], "repos/o/r/pulls/7")

    def test_current_branch_in_checkout_repo(self):
        with (
            mock.patch.object(ops, "git", return_value="feat"),
            mock.patch.object(ops, "api", return_value=[]) as api,
        ):
            self.assertIsNone(ops.get_pr())
        api.assert_called_once_with(
            "repos/{owner}/{repo}/pulls?head={owner}:feat&state=open"
        )

    def test_detached_head(self):
        with (
            mock.patch.object(ops, "git", return_value=""),
            mock.patch.object(ops, "api") as api,
            self.assertRaises(ops.OpsError),
        ):
            ops.get_pr()
        api.assert_not_called()


class IssuePrsTest(unittest.TestCase):
    def test_every_open_pr_closing_the_issue(self):
        prs = [
            pr(1, "Closes #5"),
            pr(2, "See #5"),
            pr(3, "Fixes o/r#5"),
            pr(4, "Closes #50"),
        ]
        with (
            mock.patch.object(ops, "api_list", return_value=prs),
            mock.patch.object(
                ops, "api", side_effect=lambda path: pr(int(path.rsplit("/", 1)[1]))
            ),
        ):
            self.assertEqual([p["number"] for p in ops.issue_prs("5")], [1, 3])


class ChecksTest(unittest.TestCase):
    def test_exit_code(self):
        self.assertEqual(ops.checks_exit_code([{"conclusion": "success"}]), 0)
        self.assertEqual(
            ops.checks_exit_code(
                [{"conclusion": "success"}, {"conclusion": "skipped"}]
            ),
            0,
        )
        self.assertEqual(
            ops.checks_exit_code(
                [{"conclusion": "success"}, {"conclusion": "failure"}]
            ),
            1,
        )
        self.assertEqual(ops.checks_exit_code([{"conclusion": ""}]), 1)

    def test_fails_when_no_run_succeeded(self):
        self.assertEqual(ops.checks_exit_code([{"conclusion": "skipped"}]), 1)
        self.assertEqual(
            ops.checks_exit_code(
                [{"conclusion": "skipped"}, {"conclusion": "neutral"}]
            ),
            1,
        )
        with self.assertRaises(ops.OpsError):
            ops.checks_exit_code([])

    def view(self, status, conclusion):
        run = {
            "databaseId": 1,
            "name": "ci",
            "status": status,
            "conclusion": conclusion,
        }
        return json.dumps([{"databaseId": 1}]), "", json.dumps(run)

    def test_watch_reports_completed_runs(self):
        with mock.patch.object(
            ops, "gh", side_effect=self.view("completed", "success")
        ):
            self.assertEqual(
                ops.watch_checks("abc"),
                [{"id": 1, "name": "ci", "conclusion": "success"}],
            )

    def test_watch_fails_on_unfinished_run(self):
        with (
            mock.patch.object(ops, "gh", side_effect=self.view("in_progress", "")),
            self.assertRaises(ops.OpsError),
        ):
            ops.watch_checks("abc")


class CloudRouteTest(unittest.TestCase):
    def test_mark_ready_routes(self):
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}),
            mock.patch.object(ops, "gh", return_value="not json") as gh,
        ):
            ops.mark_ready(3, "o/r")
        gh.assert_called_once_with(
            "api", "repos/o/r/pulls/3/ccr/ready_for_review", "-X", "POST"
        )
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}),
            mock.patch.object(ops, "gh") as gh,
        ):
            ops.mark_ready(3, "o/r")
        gh.assert_called_once_with("pr", "ready", "3", "-R", "o/r")


class FetchThreadsTest(unittest.TestCase):
    def test_graphql_mapping(self):
        node = {
            "isResolved": False,
            "path": "a.py",
            "line": 3,
            "comments": {
                "nodes": [
                    {
                        "databaseId": 1,
                        "author": {"login": "coderabbitai", "__typename": "Bot"},
                        "body": "x",
                    },
                    {"databaseId": 2, "author": None, "body": "y"},
                ]
            },
            "lastComment": {
                "nodes": [{"author": {"login": "claude", "__typename": "Bot"}}]
            },
        }
        data = {
            "data": {
                "repository": {"pullRequest": {"reviewThreads": {"nodes": [node]}}}
            }
        }
        with mock.patch.object(ops, "api", return_value=data):
            [t] = ops.graphql_threads(9, "o/r")
        self.assertEqual(
            [(c["id"], c["author"]) for c in t["comments"]], [(1, BOT), (2, None)]
        )
        self.assertEqual(t["last"], CLAUDE)

    def test_graphql_missing_pr(self):
        data = {"data": {"repository": {"pullRequest": None}}}
        with (
            mock.patch.object(ops, "api", return_value=data),
            self.assertRaises(ops.OpsError),
        ):
            ops.graphql_threads(9, "o/r")

    def test_cloud_mapping(self):
        comments = [
            {
                "id": 2,
                "created_at": "2026-01-02",
                "user": {"login": "claude[bot]", "type": "Bot"},
                "body": "b",
            },
            {
                "id": 1,
                "created_at": "2026-01-01",
                "user": {"login": "tyler", "type": "User"},
                "body": "a",
            },
        ]
        threads = [
            {"resolved": False, "path": "a.py", "line": 3, "comment_ids": [2, 1, 99]}
        ]
        with (
            mock.patch.object(ops, "api_list", return_value=comments),
            mock.patch.object(ops, "api", return_value=threads),
        ):
            [t] = ops.cloud_threads(9, "o/r")
        self.assertEqual(
            [(c["id"], c["author"]) for c in t["comments"]], [(1, PERSON), (2, CLAUDE)]
        )
        self.assertEqual(t["last"], CLAUDE)


class MainTest(unittest.TestCase):
    def test_unexpected_response_is_one_line(self):
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}),
            mock.patch.object(ops, "api", return_value={"data": {}}),
            self.assertRaises(SystemExit) as exit,
        ):
            ops.main(["threads", "9", "--repo", "o/r"])
        self.assertIn("unexpected response", str(exit.exception.code))

    def test_gh_failure_names_the_command_not_its_arguments(self):
        error = ops.subprocess.CalledProcessError(
            1, ["gh", "api", "repos/o/r/issues", "-f", "body=long body"], stderr="boom"
        )
        with (
            mock.patch.object(ops, "gh", side_effect=error),
            self.assertRaises(SystemExit) as exit,
        ):
            ops.main(["create-issue", "--title", "t", "--body", "long body"])
        self.assertEqual(
            exit.exception.code,
            "`gh api repos/o/r/issues` failed with exit code 1\nboom",
        )


class BodyFileTest(unittest.TestCase):
    def test_gh_reads_the_body_file(self):
        with (
            mock.patch.object(ops, "api", return_value=None) as api,
            self.assertRaises(SystemExit) as exit,
        ):
            ops.main(["edit-issue", "o/r#4", "--body-file", "plan.md"])
        self.assertEqual(exit.exception.code, 0)
        api.assert_called_once_with(
            "repos/o/r/issues/4", "-X", "PATCH", "-F", "body=@plan.md"
        )


if __name__ == "__main__":
    unittest.main()
