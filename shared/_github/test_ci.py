import json
import unittest
from unittest import mock

from _github import ci
from _github.client import OpsError


class ChecksExitCodeTest(unittest.TestCase):
    def test_passes_when_every_run_passed(self):
        self.assertEqual(ci.checks_exit_code([{"conclusion": "success"}]), 0)
        self.assertEqual(
            ci.checks_exit_code([{"conclusion": "success"}, {"conclusion": "skipped"}]),
            0,
        )
        self.assertEqual(
            ci.checks_exit_code([{"conclusion": "success"}, {"conclusion": "failure"}]),
            1,
        )
        self.assertEqual(ci.checks_exit_code([{"conclusion": ""}]), 1)

    def test_fails_when_no_run_succeeded(self):
        self.assertEqual(ci.checks_exit_code([{"conclusion": "skipped"}]), 1)
        self.assertEqual(
            ci.checks_exit_code([{"conclusion": "skipped"}, {"conclusion": "neutral"}]),
            1,
        )
        with self.assertRaises(OpsError):
            ci.checks_exit_code([])


class WatchChecksTest(unittest.TestCase):
    def outputs(self, status, conclusion):
        """gh's outputs for listing, watching, and viewing one run."""
        run = {
            "databaseId": 1,
            "name": "ci",
            "status": status,
            "conclusion": conclusion,
        }
        return json.dumps([{"databaseId": 1}]), "", json.dumps(run)

    def test_reports_completed_runs(self):
        with mock.patch.object(
            ci, "gh", side_effect=self.outputs("completed", "success")
        ):
            self.assertEqual(
                ci.watch_checks(sha="abc"),
                [{"id": 1, "name": "ci", "conclusion": "success"}],
            )

    def test_fails_on_unfinished_run(self):
        with (
            mock.patch.object(ci, "gh", side_effect=self.outputs("in_progress", "")),
            self.assertRaises(OpsError),
        ):
            ci.watch_checks(sha="abc")
