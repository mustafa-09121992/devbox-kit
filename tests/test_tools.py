"""Unit tests for devbox_kit.tools."""

from __future__ import annotations

import base64
import json
import unittest
from datetime import datetime, timezone

from devbox_kit import tools


class TestDevBoxTools(unittest.TestCase):
    def test_format_json_valid_sort_minify_and_error(self):
        res = tools.format_json('{"b": 1, "a": 2}', sort_keys=True)
        self.assertTrue(res["valid"])
        self.assertEqual(res["output"], '{\n  "a": 2,\n  "b": 1\n}')

        mini = tools.format_json('{"b": 1, "a": 2}', sort_keys=True, minify=True)
        self.assertEqual(mini["output"], '{"a":2,"b":1}')

        bad = tools.format_json('{"a": }')
        self.assertFalse(bad["valid"])
        self.assertIn("line", bad["error"])

    def test_regex_matches_and_groups(self):
        res = tools.test_regex(r"(\w+)@(\w+\.\w+)", "Mail a@b.io and c@d.com")
        self.assertTrue(res["valid"])
        self.assertEqual(res["count"], 2)
        self.assertEqual(res["matches"][0]["groups"], ["a", "b.io"])

        bad = tools.test_regex(r"[unclosed", "abc")
        self.assertFalse(bad["valid"])

    def test_decode_jwt(self):
        def b64u(obj: dict) -> str:
            return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")

        tok = f"{b64u({'alg': 'HS256', 'typ': 'JWT'})}.{b64u({'sub': '42', 'exp': 4102444800})}.sig"
        res = tools.decode_jwt(f"Bearer {tok}")
        self.assertTrue(res["valid"])
        self.assertEqual(res["header"]["alg"], "HS256")
        self.assertEqual(res["payload"]["sub"], "42")
        self.assertFalse(res["expired"])
        self.assertTrue(res["signature_present"])

        bad = tools.decode_jwt("not-a-jwt")
        self.assertFalse(bad["valid"])

    def test_cron_next_runs(self):
        start = datetime(2026, 1, 5, 8, 30, tzinfo=timezone.utc)  # Monday
        res = tools.cron_next_runs("0 9 * * 1-5", count=3, start_from=start)
        self.assertTrue(res["valid"])
        self.assertEqual(
            res["next_runs"],
            [
                "2026-01-05 09:00 UTC",
                "2026-01-06 09:00 UTC",
                "2026-01-07 09:00 UTC",
            ],
        )
        self.assertIn("weekdays", res["description"])

        bad = tools.cron_next_runs("0 9 *")
        self.assertFalse(bad["valid"])

    def test_encode_decode_hashes_and_ids(self):
        enc = tools.encode_decode("b64-encode", "devbox")
        self.assertEqual(enc["output"], "ZGV2Ym94")
        dec = tools.encode_decode("b64-decode", "ZGV2Ym94")
        self.assertEqual(dec["output"], "devbox")

        uenc = tools.encode_decode("url-encode", "a b/c")
        self.assertEqual(uenc["output"], "a%20b%2Fc")

        hashes = tools.compute_hashes("hello")
        self.assertEqual(
            hashes["sha256"],
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
        )

        ids = tools.generate_ids(count=2)
        self.assertEqual(len(ids["uuids"]), 2)
        self.assertEqual(len(ids["tokens"]), 2)

    def test_unified_diff(self):
        same = tools.unified_diff("a\nb\n", "a\nb\n")
        self.assertTrue(same["identical"])

        diff = tools.unified_diff("a\nb\n", "a\nc\n")
        self.assertFalse(diff["identical"])
        self.assertEqual(diff["additions"], 1)
        self.assertEqual(diff["deletions"], 1)
        self.assertIn("-b", diff["diff"])
        self.assertIn("+c", diff["diff"])


if __name__ == "__main__":
    unittest.main()
