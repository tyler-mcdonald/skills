import importlib.util
import unittest
from pathlib import Path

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

    def test_rejects_other_text(self):
        for ref in ("abc", "o/r12"):
            with self.assertRaises(ops.OpsError):
                ops.parse_ref(ref)


class ClosedIssuesTest(unittest.TestCase):
    def test_keywords(self):
        body = "Adds it.\n\nCloses #1, fixes #2 and Resolved #3. See #4."
        self.assertEqual(ops.closed_issues(body), [1, 2, 3])

    def test_exact_number(self):
        self.assertEqual(ops.closed_issues("Closes #123"), [123])
        self.assertEqual(ops.closed_issues(None), [])


class ThreadsToHandleTest(unittest.TestCase):
    def handle(self, *threads):
        return list(ops.threads_to_handle(threads))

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


if __name__ == "__main__":
    unittest.main()
