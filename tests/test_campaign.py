"""End-to-end tests for the agent command. All campaigns here are fictional."""

from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "check-campaign-links"
sys.path.insert(0, str(SKILL / "scripts"))
import campaign_cli as cli


def execute(*args, raw=b"", code=0, installed=False):
    path = SKILL / "scripts" / "campaign_cli.py" if installed else ROOT / "campaign.py"
    result = subprocess.run(
        [sys.executable, "-B", str(path), *args], capture_output=True, input=raw, timeout=5,
    )
    if result.returncode != code or result.stderr:
        raise AssertionError((result.returncode, result.stderr[:300]))
    return result.stdout


def report(*args, payload, code=0):
    result = json.loads(execute(*args, raw=json.dumps(payload).encode(), code=code))
    if result["retry_authorized"] is not False:
        raise AssertionError("Checks must never grant retry authority")
    return result


class Command(unittest.TestCase):
    def setUp(self):
        self.queue = cli.sample("queue")
        self.delivery = cli.sample("receipts")

    def test_demo_works_both_ways(self):
        out = execute("demo")
        self.assertEqual(out, execute("demo", installed=True))
        for rid in ("row01", "row04", "C01", "C02", "C03"):
            self.assertIn(rid, out.decode())
        self.assertNotIn(b"example.org", out)

    def test_hold_and_review_are_separate(self):
        result = report("queue", "--strict", payload=self.queue, code=1)
        self.assertEqual(result["status"], "attention")
        self.assertEqual(result["ids_by_decision"], {
            "hold": ["row01", "row02", "row03"], "review": ["row04"], "match": ["row05"],
        })
        self.assertNotIn("example.org", json.dumps(result))
        self.assertNotIn("acct1", json.dumps(result))

    def test_one_outcome_per_receipt(self):
        result = report("receipts", "--strict", payload=self.delivery, code=1)
        self.assertEqual(result["ids_by_result"], {
            "observed": ["C01"], "different": ["C02"], "unresolved": ["C03"],
        })
        self.assertIn("C01", result["by_reason"]["record_found_despite_error"])
        self.assertNotIn("example.org", json.dumps(result))
        self.assertNotIn("did:plc:", json.dumps(result))

    def test_strict_conflicting_sender_claim(self):
        d = self.delivery
        d["attempts"] = d["attempts"][:1]
        d["expected"] = d["expected"][:1]
        d["response"]["posts"] = d["response"]["posts"][:1]
        self.assertEqual(report("receipts", "--strict", payload=d, code=1)["status"], "attention")
        d["attempts"][0]["state"] = "published"
        self.assertEqual(report("receipts", "--strict", payload=d)["status"], "checked")

    def test_counts_only_drops_identifiers(self):
        self.queue["previous"] = {
            "as_of": "2026-12-17T12:00:00Z", "response": deepcopy(self.queue["response"]),
        }
        for mode, data, prefix in [("queue", self.queue, "row0"), ("receipts", self.delivery, "C0")]:
            r = report(mode, "--counts-only", payload=data)
            self.assertEqual(r["status"], "attention")
            self.assertNotIn(prefix, json.dumps(r))
            self.assertNotIn("ids_by_", json.dumps(r))

    def test_unapproved_extra_rows_need_attention(self):
        self.queue["approved"] = self.queue["approved"][-1:]
        self.assertEqual(report("queue", "--strict", payload=self.queue, code=1)["decision"], "review_scope")
        self.queue["response"]["posts"] = self.queue["response"]["posts"][-1:]
        self.assertEqual(report("queue", "--strict", payload=self.queue)["status"], "checked")

    def test_large_sample_matches_published_report(self):
        expected = json.loads((ROOT / "examples/queue-report.json").read_bytes())
        data = json.loads((ROOT / "examples/queue-63.json").read_bytes())
        observed = report("queue", payload=data)
        self.assertEqual({k: observed[k] for k in expected}, expected)
        ids = [k for group in observed["ids_by_decision"].values() for k in group]
        self.assertEqual(Counter(ids), Counter(row["id"] for row in data["approved"]))

    def test_no_input_echo_on_error(self):
        for raw in [b'{"wrong":"sensitive"}', b'{"x":1,"x":2}', b'null', b'NaN', b'\xff',
                    b'[' * 10000, b'x' * (2 * 1024 * 1024 + 1)]:
            result = execute("queue", raw=raw, code=2)
            self.assertNotIn(b"sensitive", result)
            self.assertEqual(json.loads(result)["status"], "invalid")
        self.assertNotIn(b"sensitive", execute("receipts", "--sensitive", code=2))

    def test_invalid_tid_is_rejected(self):
        d = self.delivery
        for row in (d["response"]["posts"][0], d["attempts"][0]):
            row["uri"] = row["uri"][:-13] + "z" * 13
        self.assertEqual(report("receipts", payload=d, code=2)["status"], "invalid")

    def test_freshness_inclusive_and_future_rejected(self):
        args = cli.options(["queue", "--fresh-within", "10"])
        observed = datetime(2026, 12, 17, 18, 15, tzinfo=timezone.utc)
        for offset, status in [(-1, "unusable_time"), (0, "attention"),
                               (600, "attention"), (601, "unusable_time")]:
            r = cli.compare(args, self.queue, observed + timedelta(seconds=offset))
            self.assertEqual(r["status"], status)
            if status == "unusable_time":
                self.assertNotIn("ids_by_decision", r)

    def test_passed_publication_time_cannot_look_pending(self):
        self.queue["as_of"] = "2026-12-19T12:59:00Z"
        now = datetime(2026, 12, 19, 13, 0, tzinfo=timezone.utc)
        result = cli.compare(cli.options(["queue", "--fresh-within", "2"]), self.queue, now)
        self.assertEqual(result["status"], "time_passed")
        self.assertNotIn("counts", result)

    def test_tighter_receipt_age_limit_wins(self):
        now = datetime(2026, 12, 17, 10, 5, tzinfo=timezone.utc)
        args = cli.options(["receipts", "--fresh-within", "30"])
        self.assertEqual(cli.compare(args, self.delivery, now)["status"], "unusable_time")
        self.delivery["max_age_minutes"] = 90
        self.assertEqual(cli.compare(args, self.delivery, now)["status"], "attention")
        args = cli.options(["receipts", "--fresh-within", "5"])
        self.assertEqual(cli.compare(args, self.delivery, now)["status"], "unusable_time")

    def test_freshness_rejection_exit_code(self):
        self.queue["as_of"] = "2001-01-01T00:00Z"
        out = report("queue", "--fresh-within", "30", payload=self.queue, code=1)
        self.assertEqual(out["status"], "unusable_time")
        self.assertNotIn("counts", out)
        for n in ["0", "-1", "10081", "none"]:
            report("queue", "--fresh-within", n, payload=self.queue, code=2)


if __name__ == "__main__":
    unittest.main()
