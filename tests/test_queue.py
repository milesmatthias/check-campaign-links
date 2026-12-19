"""Adversarial tests for the local approved-calendar comparison."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
from replay import SKILL, audit_queue as audit, replay, synthetic


class Queue(unittest.TestCase):
    def setUp(self):
        self.sample = json.loads((SKILL / "references/queue.json").read_text())
        self.p = self.sample["response"]["posts"][-1]
        self.a = self.sample["approved"][-1]

    def test_mix_and_reversal(self):
        data = synthetic()
        r = audit.evaluate(data)
        self.assertEqual(len(r["exceptions"]["expected_url_absent"]), 2)
        self.assertEqual(len(r["exceptions"]["paragraphs_collapsed"]), 26)
        data["response"]["posts"].reverse()
        self.assertEqual(r, audit.evaluate(data))
        self.assertEqual(replay()["stress"]["checker"]["counts"]["hold"], 33)

    def test_smoke(self):
        raw = json.dumps(self.sample).encode()
        p = subprocess.run([sys.executable, "-B", "scripts/audit_queue.py"], input=raw, cwd=SKILL, capture_output=True, timeout=5)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stderr, b"")
        self.assertNotIn(b"example.org", p.stdout)
        self.assertNotIn(b"Release", p.stdout)
        self.assertEqual(json.loads(p.stdout)["counts"], {"match": 1, "review": 1, "hold": 3})

    def test_flags(self):
        r = audit.evaluate(self.sample)
        for k, row in (("different_provider", "row01"), ("different_account", "row01"),
                      ("expected_url_absent", "row02"), ("paragraphs_collapsed", "row03"),
                      ("nbsp_encoding_difference", "row04")):
            self.assertEqual(r["exceptions"][k], [row])
        self.assertNotIn("different_time", r["exceptions"])

    def test_overdue_and_zone(self):
        self.sample["as_of"] = self.a["at"]
        self.assertIn("row05", audit.evaluate(self.sample)["exceptions"]["mistimed_or_overdue"])
        for t in ["2026-02-29T12:00Z", "2026-12-05T12:00", "2026-12-05T12:00-00:00",
                  "2026-12-05T12:00+13:90", "2026-12-05T12:00+24:00", "today"]:
            with self.assertRaises(ValueError):
                audit.instant(t)

    def test_no_midnight_carry(self):
        for stamp in ("2026-12-03T24:00:00.5Z", "2026-12-04T24:00+04:00", "2026-12-03T24:00:00Z"):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                audit.instant(stamp)

    def test_ambiguous(self):
        self.sample["response"]["posts"].append(self.p)
        self.assertEqual(audit.evaluate(self.sample)["exceptions"]["duplicate_saved_id"], ["row05"])
        self.sample["response"]["posts"] = []
        self.assertEqual(audit.evaluate(self.sample)["counts"]["review"], 5)

    def test_held_together(self):
        self.a["group"] = "launch"
        self.sample["approved"][0]["group"] = "launch"
        self.assertEqual(audit.evaluate(self.sample)["exceptions"]["dependent_row_needs_review"], ["row05"])

    def test_escapes(self):
        for s in ["\u200b", "<a>text</a>", "~~~\nhi", "a](b)", "a\x00b"]:
            self.a["text"] = self.p["content"] = s
            self.assertEqual(audit.evaluate(self.sample)["counts"]["match"], 0)

    def test_extra_row_and_bad_fields(self):
        self.sample["approved"] = [self.a]
        self.assertEqual(audit.evaluate(self.sample)["decision"], "review_scope")
        self.p["unknown"] = True
        with self.assertRaises(ValueError):
            audit.evaluate(self.sample)

    def test_recheck(self):
        from copy import deepcopy
        self.sample["previous"] = {"as_of": "2026-12-17T16:00Z", "response": deepcopy(self.sample["response"])}
        self.sample["response"]["posts"][1]["content"] = self.sample["approved"][1]["text"]
        self.p["state"] = "DRAFT"
        report = audit.evaluate(self.sample)
        self.assertEqual(report["recheck"]["changes"]["no_longer_flagged"], ["row02"])
        self.assertEqual(report["recheck"]["changes"]["newly_flagged"], ["row05"])
        summary = audit.evaluate(self.sample, counts_only=True)
        self.assertNotIn("row0", json.dumps(summary))
        self.assertEqual(summary["recheck"]["changes"]["still_flagged"], 3)
        self.assertEqual(sum(summary["recheck"]["changes"].values()), 5)
        self.sample["previous"]["as_of"] = self.sample["as_of"]
        with self.assertRaises(ValueError):
            audit.evaluate(self.sample)

    def test_strict_json_recheck_preserves_prior_publication(self):
        old = json.loads(json.dumps(self.sample["response"]))
        old["posts"][-1]["state"] = "PUBLISHED"
        self.sample["previous"] = {"as_of": "2026-01-01T00:00:00Z", "response": old}
        result = audit.evaluate(self.sample)
        self.assertEqual(result["exceptions"]["prior_publication_evidence"], ["row05"])
        self.assertIn("row05", result["recheck"]["changes"]["still_flagged"])

    def test_changed_without_text_change(self):
        self.p["publishDate"] = "2026-12-19T08:04:01-05:00"
        self.p["state"] = "DRAFT"
        report = audit.evaluate(self.sample)
        self.assertEqual(report["exceptions"]["different_time"], ["row05"])
        self.assertEqual(report["exceptions"]["state_is_not_queue"], ["row05"])


if __name__ == "__main__":
    unittest.main()
