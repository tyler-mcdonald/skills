import contextlib
import io
import os
import subprocess
import unittest
from unittest import mock

import github_ops as ops
from _github import ci, client, issues, pulls, threads


class ArgumentsTest(unittest.TestCase):
    def parse(self, *argv):
        """The parsed arguments, without the command name."""
        values = vars(ops.parser().parse_args(argv))
        del values["command"]
        return values

    def test_positionals_options_and_flags(self):
        self.assertEqual(
            self.parse("edit-pr", "12", "--title", "t", "--repo", "o/r"),
            {
                "number": 12,
                "title": "t",
                "body": None,
                "body_file": None,
                "base": None,
                "repo": "o/r",
            },
        )
        self.assertEqual(
            self.parse("create-pr", "--title", "t", "--body", "b", "--base", "m")[
                "draft"
            ],
            False,
        )
        self.assertEqual(
            self.parse(
                "create-pr", "--title", "t", "--body", "b", "--base", "m", "--draft"
            )["draft"],
            True,
        )
        self.assertEqual(
            self.parse("reply", "3", "4", "--body", "b"),
            {
                "number": 3,
                "comment_id": 4,
                "body": "b",
                "body_file": None,
                "repo": None,
            },
        )
        self.assertEqual(
            self.parse("ensure-label", "planned", "--color", "c"),
            {"name": "planned", "color": "c", "description": None, "repo": None},
        )

    def test_optional_positional(self):
        self.assertEqual(self.parse("pr")["number"], None)
        self.assertEqual(self.parse("pr", "--branch", "x")["branch"], "x")

    def test_required_option_and_body(self):
        for argv in (["create-issue", "--body", "b"], ["create-issue", "--title", "t"]):
            with (
                self.subTest(argv),
                mock.patch("sys.stderr"),
                self.assertRaises(SystemExit) as exit,
            ):
                ops.parser().parse_args(argv)
            self.assertEqual(exit.exception.code, 2)


class OutputTest(unittest.TestCase):
    def run_main(self, *argv):
        """Stdout and exit code of the command."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as exit:
            ops.main(argv)
        return out.getvalue(), exit.exception.code

    def test_json_including_null(self):
        with (
            mock.patch.object(client, "git", return_value="feat"),
            mock.patch.object(pulls, "api", return_value=[]),
        ):
            self.assertEqual(self.run_main("pr"), ("null\n", 0))

    def test_nothing_for_actions(self):
        with mock.patch.object(pulls, "api", return_value=None):
            self.assertEqual(self.run_main("edit-pr", "3", "--title", "t"), ("", 0))

    def test_text(self):
        with mock.patch.object(ci, "gh", return_value="log\n"):
            self.assertEqual(self.run_main("failed-log", "5"), ("log\n", 0))


class MainTest(unittest.TestCase):
    def test_unexpected_response_is_one_line(self):
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}),
            mock.patch.object(threads, "api", return_value={"data": {}}),
            self.assertRaises(SystemExit) as exit,
        ):
            ops.main(["threads", "9", "--repo", "o/r"])
        self.assertIn("unexpected response", str(exit.exception.code))

    def test_gh_failure_names_the_command_not_its_arguments(self):
        error = subprocess.CalledProcessError(
            1, ["gh", "api", "repos/o/r/issues", "-f", "body=long body"], stderr="boom"
        )
        with (
            mock.patch.object(client, "gh", side_effect=error),
            self.assertRaises(SystemExit) as exit,
        ):
            ops.main(["create-issue", "--title", "t", "--body", "long body"])
        self.assertEqual(
            exit.exception.code,
            "`gh api repos/o/r/issues` failed with exit code 1\nboom",
        )

    def test_gh_reads_the_body_file(self):
        with (
            mock.patch.object(issues, "api", return_value=None) as api,
            self.assertRaises(SystemExit) as exit,
        ):
            ops.main(["edit-issue", "o/r#4", "--body-file", "plan.md"])
        self.assertEqual(exit.exception.code, 0)
        api.assert_called_once_with(
            "repos/o/r/issues/4", "-X", "PATCH", "-F", "body=@plan.md"
        )


if __name__ == "__main__":
    unittest.main()
