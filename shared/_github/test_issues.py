import subprocess
import unittest
from pathlib import Path
from unittest import mock

from _github import issues


def issue(number, state="open", repo="o/r"):
    """A REST issue payload."""
    return {
        "id": 1000 + number,
        "number": number,
        "repository_url": f"https://api.github.com/repos/{repo}",
        "title": f"Issue {number}",
        "body": None,
        "html_url": f"https://github.com/{repo}/issues/{number}",
        "state": state,
    }


def not_found():
    """The error gh raises for a 404."""
    return subprocess.CalledProcessError(1, ["gh"], stderr="gh: Not Found (HTTP 404)")


class GetIssueTest(unittest.TestCase):
    def test_issue_with_comments(self):
        comments = [
            {"user": {"login": "ann"}, "body": "hi"},
            {"user": None, "body": "x"},
        ]
        with (
            mock.patch.object(issues, "api", return_value=issue(5)) as api,
            mock.patch.object(issues, "api_list", return_value=comments) as api_list,
        ):
            result = issues.get_issue("o/r#5")
        api.assert_called_once_with("repos/o/r/issues/5")
        api_list.assert_called_once_with("repos/o/r/issues/5/comments")
        self.assertEqual(
            result,
            {
                "number": 5,
                "repo": "o/r",
                "title": "Issue 5",
                "body": "",
                "url": "https://github.com/o/r/issues/5",
                "state": "open",
                "parent": None,
                "comments": [
                    {"author": "ann", "body": "hi"},
                    {"author": None, "body": "x"},
                ],
            },
        )

    def test_parent_url(self):
        sub = {
            **issue(5),
            "parent_issue_url": "https://api.github.com/repos/o/r/issues/1",
        }
        self.assertEqual(issues.parent_url(sub), "https://github.com/o/r/issues/1")


class CreateIssueTest(unittest.TestCase):
    def test_creates_in_repo(self):
        with mock.patch.object(issues, "api", return_value=issue(9)) as api:
            result = issues.create_issue(title="T", body=Path("b.md"), repo="o/r")
        api.assert_called_once_with(
            "repos/o/r/issues", "-f", "title=T", "-F", "body=@b.md"
        )
        self.assertEqual(
            result, {"number": 9, "url": "https://github.com/o/r/issues/9"}
        )


class EditIssueTest(unittest.TestCase):
    def test_sends_only_given_fields(self):
        with mock.patch.object(issues, "api") as api:
            issues.edit_issue("3", title="New")
        api.assert_called_once_with(
            "repos/{owner}/{repo}/issues/3", "-X", "PATCH", "-f", "title=New"
        )


class AddBlockerTest(unittest.TestCase):
    def test_links_by_blocker_id(self):
        with mock.patch.object(issues, "api", side_effect=[issue(2), None]) as api:
            issues.add_blocker("o/r#1", "o/r#2")
        self.assertEqual(api.call_args_list[0].args, ("repos/o/r/issues/2",))
        self.assertEqual(
            api.call_args_list[1].args,
            ("repos/o/r/issues/1/dependencies/blocked_by", "-F", "issue_id=1002"),
        )


class OpenBlockersTest(unittest.TestCase):
    def test_only_open_blockers(self):
        blockers = [issue(2), issue(3, state="closed"), issue(4, repo="x/y")]
        with mock.patch.object(issues, "api_list", return_value=blockers) as api_list:
            result = issues.open_blockers("o/r#1")
        api_list.assert_called_once_with("repos/o/r/issues/1/dependencies/blocked_by")
        self.assertEqual(
            result,
            [
                {
                    "number": 2,
                    "title": "Issue 2",
                    "url": "https://github.com/o/r/issues/2",
                    "repo": "o/r",
                },
                {
                    "number": 4,
                    "title": "Issue 4",
                    "url": "https://github.com/x/y/issues/4",
                    "repo": "x/y",
                },
            ],
        )


class EnsureLabelTest(unittest.TestCase):
    def test_existing_label(self):
        with mock.patch.object(issues, "api") as api:
            issues.ensure_label("needs review", repo="o/r")
        api.assert_called_once_with("repos/o/r/labels/needs%20review")

    def test_creates_missing_label(self):
        with mock.patch.object(issues, "api", side_effect=[not_found(), None]) as api:
            issues.ensure_label("planned", color="fff", repo="o/r")
        self.assertEqual(
            api.call_args_list[1].args,
            ("repos/o/r/labels", "-f", "name=planned", "-f", "color=fff"),
        )

    def test_other_errors_raise(self):
        error = subprocess.CalledProcessError(1, ["gh"], stderr="HTTP 500")
        with (
            mock.patch.object(issues, "api", side_effect=error) as api,
            self.assertRaises(subprocess.CalledProcessError),
        ):
            issues.ensure_label("planned", repo="o/r")
        api.assert_called_once()


class AddLabelTest(unittest.TestCase):
    def test_adds_label(self):
        with mock.patch.object(issues, "api") as api:
            issues.add_label("https://github.com/o/r/pull/4", "bug")
        api.assert_called_once_with("repos/o/r/issues/4/labels", "-f", "labels[]=bug")


class AddSubIssueTest(unittest.TestCase):
    def test_links_by_child_id(self):
        with mock.patch.object(issues, "api", side_effect=[issue(2), None]) as api:
            issues.add_sub_issue("o/r#1", "o/r#2")
        self.assertEqual(api.call_args_list[0].args, ("repos/o/r/issues/2",))
        self.assertEqual(
            api.call_args_list[1].args,
            ("repos/o/r/issues/1/sub_issues", "-F", "sub_issue_id=1002"),
        )


class SubIssuesTest(unittest.TestCase):
    def test_only_open_sub_issues_in_order(self):
        subs = [issue(3), issue(2, state="closed"), issue(4)]
        with mock.patch.object(issues, "api_list", return_value=subs) as api_list:
            result = issues.sub_issues("o/r#1")
        api_list.assert_called_once_with("repos/o/r/issues/1/sub_issues")
        self.assertEqual([i["number"] for i in result], [3, 4])
