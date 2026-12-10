import os
import unittest
from unittest import mock

from _github import client, pulls
from _github.client import OpsError


def pr(number, body="", repo="o/r"):
    """A REST PR payload."""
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


class ClosedIssuesTest(unittest.TestCase):
    def test_keywords(self):
        body = "Adds it.\n\nCloses #1, fixes #2 and Resolved #3. See #4."
        self.assertEqual(pulls.closed_issues(body, "o/r"), [1, 2, 3])

    def test_exact_number(self):
        self.assertEqual(pulls.closed_issues("Closes #123", "o/r"), [123])
        self.assertEqual(pulls.closed_issues(None, "o/r"), [])

    def test_colon_repo_and_url_forms(self):
        body = (
            "Closes: #1\nFixes O/R#2\n"
            "Resolves https://github.com/o/r/issues/3\n"
            "Closes x/y#4\nFixes https://github.com/x/y/issues/5"
        )
        self.assertEqual(pulls.closed_issues(body, "o/r"), [1, 2, 3])


class GetPrTest(unittest.TestCase):
    def test_finds_branch_pr(self):
        with mock.patch.object(pulls, "api", side_effect=[[pr(7)], pr(7)]) as api:
            self.assertEqual(pulls.get_pr(repo="o/r", branch="feat/x")["number"], 7)
        self.assertEqual(
            api.call_args_list[0].args[0],
            "repos/o/r/pulls?head=o:feat%2Fx&state=open",
        )
        self.assertEqual(api.call_args_list[1].args[0], "repos/o/r/pulls/7")

    def test_current_branch_in_checkout_repo(self):
        with (
            mock.patch.object(client, "git", return_value="feat"),
            mock.patch.object(pulls, "api", return_value=[]) as api,
        ):
            self.assertIsNone(pulls.get_pr())
        api.assert_called_once_with(
            "repos/{owner}/{repo}/pulls?head={owner}:feat&state=open"
        )

    def test_detached_head(self):
        with (
            mock.patch.object(client, "git", return_value=""),
            mock.patch.object(pulls, "api") as api,
            self.assertRaises(OpsError),
        ):
            pulls.get_pr()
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
            mock.patch.object(pulls, "api_list", return_value=prs),
            mock.patch.object(
                pulls, "api", side_effect=lambda path: pr(int(path.rsplit("/", 1)[1]))
            ),
        ):
            self.assertEqual([p["number"] for p in pulls.issue_prs("5")], [1, 3])


class MarkReadyTest(unittest.TestCase):
    def test_routes_by_session(self):
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}),
            mock.patch.object(pulls, "gh", return_value="not json") as gh,
        ):
            pulls.mark_ready(3, repo="o/r")
        gh.assert_called_once_with(
            "api", "repos/o/r/pulls/3/ccr/ready_for_review", "-X", "POST"
        )
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}),
            mock.patch.object(pulls, "gh") as gh,
        ):
            pulls.mark_ready(3, repo="o/r")
        gh.assert_called_once_with("pr", "ready", "3", "-R", "o/r")
