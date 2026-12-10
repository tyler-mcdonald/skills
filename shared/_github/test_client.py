import unittest
from unittest import mock

from _github import client


class ParseRefTest(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(client.parse_ref("12"), (None, 12))
        self.assertEqual(client.parse_ref("#12"), (None, 12))
        self.assertEqual(client.parse_ref("o/r#12"), ("o/r", 12))
        self.assertEqual(
            client.parse_ref("https://github.com/o/r/issues/12"), ("o/r", 12)
        )
        self.assertEqual(
            client.parse_ref("https://github.com/o/r/pull/12"), ("o/r", 12)
        )
        self.assertEqual(
            client.parse_ref("https://github.com/o/r/pull/12/files#r1"), ("o/r", 12)
        )

    def test_rejects_other_text(self):
        for ref in (
            "abc",
            "o/r12",
            "https://example.com/docs/github.com/o/r/issues/12",
            "https://github.com/o/r/issues/12x",
        ):
            with self.assertRaises(client.OpsError):
                client.parse_ref(ref)


class PathsTest(unittest.TestCase):
    def test_issue_path(self):
        self.assertEqual(client.issue_path("o/r#4"), "repos/o/r/issues/4")
        self.assertEqual(client.issue_path("4"), "repos/{owner}/{repo}/issues/4")

    def test_api_list_fetches_100_per_page(self):
        with mock.patch.object(client, "gh", return_value="[[1], [2]]") as gh:
            self.assertEqual(client.api_list("repos/o/r/pulls"), [1, 2])
            client.api_list("repos/o/r/pulls?state=open")
        self.assertEqual(
            [c.args[-1] for c in gh.call_args_list],
            ["repos/o/r/pulls?per_page=100", "repos/o/r/pulls?state=open&per_page=100"],
        )
