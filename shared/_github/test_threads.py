import os
import unittest
from unittest import mock

from _github import threads
from _github.client import OpsError

BOT = {"login": "coderabbitai", "bot": True}
CLAUDE = {"login": "claude", "bot": True}
PERSON = {"login": "tyler", "bot": False}


def thread(*authors, resolved=False):
    """A fetched thread with one comment per author."""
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


class ThreadsToHandleTest(unittest.TestCase):
    def handle(self, *fetched):
        """The threads the `threads` command would print."""
        return [threads.thread_output(t) for t in fetched if threads.needs_reply(t)]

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
        self.assertEqual(threads.commenter("claude[bot]", True), CLAUDE)

    def test_uses_last_author_past_fetched_comments(self):
        cut_short = dict(thread(BOT, PERSON), last=CLAUDE)
        self.assertEqual(self.handle(cut_short), [])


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
        with mock.patch.object(threads, "api", return_value=data):
            [t] = threads.graphql_threads(9, "o/r")
        self.assertEqual(
            [(c["id"], c["author"]) for c in t["comments"]], [(1, BOT), (2, None)]
        )
        self.assertEqual(t["last"], CLAUDE)

    def test_graphql_missing_pr(self):
        data = {"data": {"repository": {"pullRequest": None}}}
        with (
            mock.patch.object(threads, "api", return_value=data),
            self.assertRaises(OpsError),
        ):
            threads.graphql_threads(9, "o/r")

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
        fetched = [
            {"resolved": False, "path": "a.py", "line": 3, "comment_ids": [2, 1, 99]}
        ]
        with (
            mock.patch.object(threads, "api_list", return_value=comments),
            mock.patch.object(threads, "api", return_value=fetched),
        ):
            [t] = threads.cloud_threads(9, "o/r")
        self.assertEqual(
            [(c["id"], c["author"]) for c in t["comments"]], [(1, PERSON), (2, CLAUDE)]
        )
        self.assertEqual(t["last"], CLAUDE)


class ReviewThreadsTest(unittest.TestCase):
    def test_routes_by_session(self):
        for remote, used, unused in (
            ("true", "cloud_threads", "graphql_threads"),
            ("", "graphql_threads", "cloud_threads"),
        ):
            with (
                self.subTest(remote=remote),
                mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": remote}),
                mock.patch.object(threads, used, return_value=[thread(BOT)]) as hit,
                mock.patch.object(threads, unused) as miss,
            ):
                [result] = threads.review_threads(9, repo="o/r")
                hit.assert_called_once_with(9, "o/r")
                miss.assert_not_called()
            self.assertEqual(result["comments"][0]["author"], "coderabbitai")

    def test_cloud_last_is_newest_fetched_comment(self):
        comments = [
            {
                "id": 1,
                "created_at": "2026-01-01",
                "user": {"login": "coderabbitai[bot]", "type": "Bot"},
                "body": "a",
            },
            {
                "id": 2,
                "created_at": "2026-01-02",
                "user": {"login": "claude[bot]", "type": "Bot"},
                "body": "b",
            },
        ]
        fetched = [
            {"resolved": False, "path": "a.py", "line": 3, "comment_ids": [1, 2, 3]}
        ]
        with (
            mock.patch.object(threads, "api_list", return_value=comments),
            mock.patch.object(threads, "api", return_value=fetched),
        ):
            [t] = threads.cloud_threads(9, "o/r")
        self.assertEqual(t["last"], CLAUDE)
