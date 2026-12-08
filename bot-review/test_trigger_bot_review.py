import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location(
    "trigger_bot_review", Path(__file__).with_name("trigger_bot_review.py")
)
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)

BOT = rb.BOTS[0]
BOX = '> - [ ] <!-- {"checkboxId":"e9bb"} --> Trigger review'
AUTOFIX = '- [ ] <!-- {"checkboxId":"2708"} --> <strong>Autofix</strong> · Keep fixing'


def comment(body, login=BOT["login"], comment_id=1):
    return {"id": comment_id, "user": {"login": login}, "body": body}


class TickTest(unittest.TestCase):
    def test_ticks_only_the_trigger_box(self):
        body = f"Review skipped\n\n{BOX}\n\n{AUTOFIX}\n"
        self.assertEqual(
            rb.tick(body, "Trigger review"),
            body.replace("> - [ ] <!--", "> - [x] <!--"),
        )

    def test_crlf_body(self):
        body = f"Review skipped\r\n{BOX}\r\n{AUTOFIX}\r\n"
        self.assertEqual(
            rb.tick(body, "Trigger review"),
            body.replace("> - [ ] <!--", "> - [x] <!--"),
        )

    def test_box_without_marker(self):
        self.assertEqual(
            rb.tick("- [ ] Trigger review", "Trigger review"), "- [x] Trigger review"
        )

    def test_ticked_box(self):
        self.assertIsNone(rb.tick(BOX.replace("[ ]", "[x]"), "Trigger review"))

    def test_label_must_end_the_line(self):
        self.assertIsNone(rb.tick("- [ ] Trigger review later", "Trigger review"))

    def test_no_box(self):
        self.assertIsNone(rb.tick("Review finished", "Trigger review"))


class FindBoxTest(unittest.TestCase):
    def test_first_bot_comment_with_box(self):
        comments = [
            comment("summary", comment_id=1),
            comment(BOX, login="someone", comment_id=2),
            comment(BOX, comment_id=3),
        ]
        self.assertEqual(rb.find_box(comments, BOT), (3, BOX.replace("[ ]", "[x]")))

    def test_no_box(self):
        self.assertIsNone(rb.find_box([comment("summary")], BOT))


class PickBotTest(unittest.TestCase):
    def test_config_present(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / BOT["config"]).touch()
            self.assertIs(rb.pick_bot(Path(root)), BOT)

    def test_no_config(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(rb.pick_bot(Path(root)))


class PollTest(unittest.TestCase):
    def run_polls(self, responses, timeout=rb.REVIEW_TIMEOUT_SECONDS):
        self.clock = clock = [0.0]
        check = mock.Mock(side_effect=responses)

        def sleep(seconds):
            clock[0] += seconds

        with (
            mock.patch.object(rb.time, "sleep", side_effect=sleep),
            mock.patch.object(rb.time, "monotonic", side_effect=lambda: clock[0]),
            mock.patch("sys.stderr"),
        ):
            result = rb.poll(check, timeout, rb.REVIEW_POLL_SECONDS)
        return result, check.call_count

    def test_failed_check_retries_next_poll(self):
        error = subprocess.CalledProcessError(1, "gh", stderr="HTTP 502")
        self.assertEqual(self.run_polls([False, error, True]), (True, 3))

    def test_hung_check_retries_next_poll(self):
        error = subprocess.TimeoutExpired("gh", rb.GH_TIMEOUT_SECONDS)
        self.assertEqual(self.run_polls([False, error, True]), (True, 3))

    def test_bad_json_retries_next_poll(self):
        error = ValueError("Expecting value")
        self.assertEqual(self.run_polls([False, error, True]), (True, 3))

    def test_first_check_failure_exits(self):
        error = subprocess.CalledProcessError(1, "gh", stderr="HTTP 404")
        with self.assertRaises(SystemExit) as exit:
            self.run_polls([error])
        self.assertIn("HTTP 404", str(exit.exception.code))

    def test_timeout(self):
        result, calls = self.run_polls(lambda: False)
        self.assertIsNone(result)
        self.assertEqual(calls, rb.REVIEW_TIMEOUT_SECONDS // rb.REVIEW_POLL_SECONDS + 1)

    def test_final_poll_at_deadline_after_slow_checks(self):
        def check():
            started = self.clock[0]
            self.clock[0] += 45
            return started >= rb.REVIEW_TIMEOUT_SECONDS

        self.assertTrue(self.run_polls(check)[0])


class MarkReadyTest(unittest.TestCase):
    def run_ready(self, error=None):
        calls = []

        def gh(*args):
            calls.append(args)
            if args[0] == "pr" and error:
                raise error
            return ""

        with mock.patch.object(rb, "gh", side_effect=gh):
            rb.mark_ready("7", "o/r")
        return calls

    def test_ready(self):
        self.assertEqual(self.run_ready(), [("pr", "ready", "7", "-R", "o/r")])

    def test_cloud_fallback(self):
        error = subprocess.CalledProcessError(
            1,
            "gh",
            stderr="HTTP 403: GitHub GraphQL is not available from Claude Code sessions",
        )
        self.assertEqual(
            self.run_ready(error)[-1],
            ("api", "-X", "POST", "repos/o/r/pulls/7/ccr/ready_for_review"),
        )

    def test_other_error_raises(self):
        error = subprocess.CalledProcessError(1, "gh", stderr="HTTP 404")
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_ready(error)


class BotReviewTest(unittest.TestCase):
    def run_review(self, has_config=True, comments=None, review_bodies=None):
        calls = []
        comments = [comment(BOX)] if comments is None else comments
        review_bodies = iter(review_bodies or [f"done {BOT['done']}"])

        def gh(*args):
            if args[:2] == ("api", "--paginate"):
                calls.append("fetch")
                return "\n".join(rb.json.dumps(c) for c in comments)
            if args[:3] == ("api", "-X", "PATCH"):
                calls.append(("patch", args[3], args[5]))
                return ""
            if args[0] == "pr":
                calls.append(("ready", args[2]))
                return ""
            calls.append("review")
            return rb.json.dumps({"body": next(review_bodies)})

        clock = [0.0]

        def sleep(seconds):
            clock[0] += seconds

        with (
            tempfile.TemporaryDirectory() as root,
            mock.patch.object(rb, "gh", side_effect=gh),
            mock.patch.object(rb.time, "sleep", side_effect=sleep),
            mock.patch.object(rb.time, "monotonic", side_effect=lambda: clock[0]),
        ):
            if has_config:
                (Path(root) / BOT["config"]).touch()
            result = rb.trigger_bot_review("7", "o/r", Path(root))
        return result, calls

    def test_triggers_then_ready_then_waits(self):
        result, calls = self.run_review(
            review_bodies=["Currently processing", BOT["done"]]
        )
        self.assertEqual(result, f"{BOT['login']} done")
        self.assertEqual(
            calls,
            [
                "fetch",
                (
                    "patch",
                    "repos/o/r/issues/comments/1",
                    f"body={BOX.replace('[ ]', '[x]')}",
                ),
                ("ready", "7"),
                "review",
                "review",
            ],
        )

    def test_no_bot(self):
        result, calls = self.run_review(has_config=False)
        self.assertEqual(result, "none")
        self.assertEqual(calls, [("ready", "7")])

    def test_no_box_exits_before_ready(self):
        with self.assertRaises(SystemExit) as exit:
            self.run_review(comments=[comment("summary")])
        self.assertIn("no 'Trigger review' box found", str(exit.exception.code))

    def test_timeout(self):
        result, _ = self.run_review(review_bodies=["Currently processing"] * 100)
        self.assertEqual(result, f"{BOT['login']} timeout")


if __name__ == "__main__":
    unittest.main()
