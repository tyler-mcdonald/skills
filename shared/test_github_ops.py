import inspect
import os
import subprocess
import unittest
from unittest import mock

import github_ops as ops
from _github import client, issues, threads


class CommandsTest(unittest.TestCase):
    def test_arguments_match_function_parameters(self):
        for name, command in ops.COMMANDS.items():
            dests = {
                names[0].lstrip("-").replace("-", "_") for names, _ in command.args
            }
            if command.body:
                dests.add("body")
            params = inspect.signature(command.func).parameters
            required = {k for k, p in params.items() if p.default is p.empty}
            with self.subTest(name):
                self.assertEqual(dests - set(params), set())
                self.assertEqual(required - dests, set())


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
