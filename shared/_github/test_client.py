import unittest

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
