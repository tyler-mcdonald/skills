import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location(
    "fetch_threads", Path(__file__).with_name("fetch_threads.py")
)
ft = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ft)

BLOCKED = subprocess.CalledProcessError(
    1,
    "gh",
    stderr="HTTP 403: GitHub GraphQL is not available from Claude Code sessions",
)


def comment(comment_id, login, kind="User", minute=0):
    return {
        "id": comment_id,
        "user": {"login": login, "type": kind},
        "body": f"comment {comment_id}",
        "created_at": f"2026-01-01T00:{minute:02}:00Z",
    }


def thread(ids, resolved=False):
    return {"resolved": resolved, "path": "a.py", "line": 3, "comment_ids": ids}


class CloudFallbackTest(unittest.TestCase):
    def fetch(self, threads, comments):
        def gh_json(*args):
            if args[1] == "graphql":
                raise BLOCKED
            if args[1].endswith("/ccr/review_threads"):
                return threads
            return [comments]

        with mock.patch.object(ft, "gh_json", side_effect=gh_json):
            return list(ft.threads_to_handle(ft.fetch_review_thread_nodes("7", "o/r")))

    def test_bot_thread_matches_graphql_shape(self):
        result = self.fetch(
            [thread([1, 2])],
            [
                comment(2, "tyler", minute=1),
                comment(1, "coderabbitai[bot]", "Bot"),
            ],
        )
        self.assertEqual(
            result,
            [
                {
                    "path": "a.py",
                    "line": 3,
                    "last": {"author": "tyler", "bot": False},
                    "comments": [
                        {
                            "id": 1,
                            "author": "coderabbitai",
                            "bot": True,
                            "body": "comment 1",
                        },
                        {"id": 2, "author": "tyler", "bot": False, "body": "comment 2"},
                    ],
                }
            ],
        )

    def test_skips_resolved_and_claude_last(self):
        result = self.fetch(
            [thread([1], resolved=True), thread([2, 3])],
            [
                comment(1, "coderabbitai[bot]", "Bot"),
                comment(2, "coderabbitai[bot]", "Bot"),
                comment(3, "claude[bot]", "Bot", minute=1),
            ],
        )
        self.assertEqual(result, [])

    def test_orders_by_time_and_skips_empty_threads(self):
        result = self.fetch(
            [thread([3, 2]), thread([99])],
            [
                comment(3, "claude[bot]", "Bot", minute=1),
                {**comment(2, "ghost"), "user": None},
            ],
        )
        self.assertEqual(result, [])

    def test_deleted_author_is_kept(self):
        result = self.fetch([thread([2])], [{**comment(2, "ghost"), "user": None}])
        self.assertEqual(result[0]["comments"][0]["author"], None)

    def test_other_errors_raise(self):
        error = subprocess.CalledProcessError(1, "gh", stderr="HTTP 404")
        with (
            mock.patch.object(ft, "gh_json", side_effect=error),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            ft.fetch_review_thread_nodes("7", "o/r")


if __name__ == "__main__":
    unittest.main()
