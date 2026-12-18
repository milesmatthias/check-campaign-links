"""Synthetic checks only. Tests use temporary directories and never send reports."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import csv
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "check-campaign-links" / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))
import campaign_cli as cli
import local_history as history
import package


def example(now, *jobs):
    as_of = (now - timedelta(minutes=1)).isoformat()
    when = (now + timedelta(hours=2)).isoformat()
    text = "No private details here. https://example.org/local-history"
    rows = [dict(id=k, account="sample-acct", provider="x", at=when, text=text) for k in jobs]
    posts = [dict(id=k, content=text, publishDate=when, state="QUEUE",
                  integration=dict(id="sample-acct", providerIdentifier="x")) for k in jobs]
    return dict(as_of=as_of, approved=rows, response=dict(posts=posts))


class LocalHistory(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.cwd = Path(work.name)
        self.folder = self.cwd / "history"
        self.now = datetime.now(timezone.utc)
        self.today = self.now.date()
        self.input = example(self.now, "first-id")
        self.opt = ["--history", str(self.folder), "--campaign", "private-key", "--fresh-within", "10"]

    def cli(self, *args, payload=None, code=0, path=ROOT / "campaign.py"):
        proc = subprocess.run([sys.executable, "-B", str(path), *args],
                              input=json.dumps(payload).encode(), cwd=self.cwd,
                              capture_output=True, timeout=8)
        self.assertEqual(proc.stderr, b"")
        self.assertEqual(proc.returncode, code)
        result = json.loads(proc.stdout)
        self.assertFalse(result["retry_authorized"])
        self.assertNotIn(str(self.cwd), str(result))
        self.assertNotIn("private-key", str(result))
        return result

    def put(self, day, key, *ids, mismatch=False):
        now = self.now + timedelta(days=day)
        data = example(now, *ids)
        if mismatch:
            data["response"]["posts"][0]["content"] = "Changed"
        result = cli.compare(cli.options(["queue", "--fresh-within", "10"]), data, now)
        return history.record(self.folder, key, data, result, now.date())

    def test_opt_in_only(self):
        self.assertNotIn("history", self.cli("queue", payload=self.input))
        for args in [["queue", "--campaign", "private-key"],
                     ["queue", "--history", str(self.folder)],
                     ["queue", *self.opt[:-2]], ["queue", "--draft"], ["demo", *self.opt],
                     ["activity"], ["activity", *self.opt], ["receipts", *self.opt, "--draft"]]:
            self.assertEqual(self.cli(*args, payload=self.input, code=2)["status"], "invalid")
        self.cli("queue", *self.opt, code=2, payload={})
        self.cli("activity", *self.opt[:2], code=2)
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_unusable_time_and_fixtures_excluded(self):
        old = example(self.now - timedelta(days=2), "sample")
        self.assertEqual(self.cli("queue", *self.opt, payload=old, code=1)["history"], "skipped_time")
        with (ROOT / "examples/approved.csv").open(encoding="utf-8", newline="") as f:
            calendar = {"approved": list(csv.DictReader(f))}
        for mode, fixture in (("queue", cli.sample("queue")),
                              ("queue", json.loads((ROOT / "examples/queue-63.json").read_bytes())),
                              ("queue", calendar), ("receipts", cli.sample("receipts"))):
            for row in fixture.get("approved", fixture.get("expected")):
                row["id"] = "renamed-" + row["id"]
            report = dict(time_basis="clock_checked", status="checked", check=mode)
            self.assertEqual(history.record(self.folder, "demo", fixture, report, self.today),
                             "skipped_example")
        self.assertFalse(self.folder.exists())

    def test_public_guide_demos_never_start_a_real_campaign(self):
        # Test the distributed executable as if a user advanced the example timestamps.
        package.build(self.cwd)
        program = self.cwd / "check-campaign-links.pyz"
        menu = json.loads((ROOT / "examples/empty-reply.json").read_bytes())
        doc = (ROOT / "docs/mcp.md").read_text(encoding="utf-8").split("## Try one post")[1]
        single = json.loads(doc.split("```json", 1)[1].split("```", 1)[0])
        for case in (menu, single):
            case["as_of"] = (self.now - timedelta(minutes=1)).isoformat()
            times = {}
            for i, row in enumerate(case["approved"]):
                row["id"] = "example-" + row["id"]
                row["at"] = (self.now + timedelta(hours=2, minutes=i)).isoformat()
                times[row["id"]] = row["at"]
            for post in case["response"]["posts"]:
                post["id"] = "example-" + post["id"]
                post["publishDate"] = times[post["id"]]
            result = self.cli("queue", "--strict", *self.opt, path=program, payload=case, code=1)
            self.assertEqual(result["status"], "attention")
            self.assertEqual(result["history"], "skipped_example")
        menu["response"]["posts"][0]["content"] = menu["approved"][1]["text"]
        result = self.cli("queue", "--strict", *self.opt, path=program, payload=menu)
        self.assertEqual(result["history"], "skipped_example")
        self.assertFalse(self.folder.exists())

    def test_later_new_campaign_only(self):
        self.assertEqual(self.put(0, "a", "one", "two", mismatch=True), "recorded")
        self.assertEqual(self.put(0, "b", "three"), "recorded")
        self.assertEqual(self.put(1, "a", "new-ids"), "already_counted")
        self.assertEqual(self.put(1, "c", "two", "four"), "overlapping_ids")
        day = self.today + timedelta(days=1)
        one = history.activity(self.folder, day, True)
        self.assertEqual(one["campaigns"], 2)
        self.assertEqual(one["first_checks_needing_attention"], 1)
        self.assertFalse(one["returned_on_different_campaign"])
        self.assertEqual(one["draft"]["use"], history.FIRST)
        self.assertEqual(self.put(1, "d", "four"), "overlapping_ids")
        self.assertEqual(self.put(1, "c", "five"), "already_counted")
        self.assertEqual(self.put(1, "e", "six"), "recorded")
        two = history.activity(self.folder, day, True)
        self.assertEqual((two["campaigns"], two["first_check_days"]), (3, 2))
        self.assertTrue(two["returned_on_different_campaign"])
        self.assertEqual(two["draft"]["use"], history.RETURN)
        self.assertEqual(two["draft"]["review_url"], one["draft"]["review_url"])
        self.assertFalse(history.activity(self.folder, self.today)["returned_on_different_campaign"])

    def test_rolling_window_never_recounts_old_label(self):
        self.put(-30, "a", "one")
        self.put(-29, "b", "two")
        self.assertEqual(history.activity(self.folder, self.today)["campaigns"], 1)
        self.assertEqual(self.put(0, "a", "three"), "already_counted")
        self.assertEqual(self.put(0, "c", "three"), "overlapping_ids")
        self.assertEqual(self.put(0, "d", "four"), "recorded")
        self.assertTrue(history.activity(self.folder, self.today)["returned_on_different_campaign"])
        future = history.activity(self.folder, self.today + timedelta(days=30), True)
        self.assertEqual(future["campaigns"], 0)
        self.assertNotIn("review_url", str(future))

    def test_redaction_and_no_network(self):
        with patch.object(socket, "socket", side_effect=AssertionError("network")):
            self.put(0, "private-key", "first-id")
            report = history.activity(self.folder, self.today, True)
        raw = (self.folder / history.FILE).read_bytes()
        for private in ("sample-acct", "private-key", "first-id", "example.org", "No private details"):
            self.assertNotIn(private.encode(), raw)
            self.assertNotIn(private, str(report))
        url = urlsplit(report["draft"]["review_url"])
        self.assertEqual((url.scheme, url.netloc, url.path),
                         ("https", "github.com", "/milesmatthias/check-campaign-links/issues/new"))
        self.assertEqual(parse_qs(url.query), {"template": ["campaign-check.yml"]})
        self.assertNotIn(self.today.isoformat(), str(report))
        self.assertNotIn("draft", history.activity(self.folder, self.today))

    def test_racing_agents_record_one_campaign(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.put(0, "a", "one"), range(8)))
        self.assertEqual(results.count("recorded"), 1)
        self.assertEqual(results.count("already_counted"), 7)

    @unittest.skipUnless(os.name == "posix", "needs Unix permission checks")
    def test_no_symlinks_or_shared_directory(self):
        self.folder.mkdir(mode=0o700)
        target = self.cwd / "elsewhere"
        target.write_bytes(b"leave me alone")
        path = self.folder / history.FILE
        path.symlink_to(target)
        result = self.cli("queue", *self.opt, payload=self.input)
        self.assertEqual((result["history"], result["status"]), ("unavailable", "checked"))
        self.assertEqual(target.read_bytes(), b"leave me alone")
        path.unlink()
        self.folder.chmod(0o755)
        self.input["response"]["posts"][0]["state"] = "ERROR"
        result = self.cli("queue", "--strict", *self.opt, payload=self.input, code=1)
        self.assertEqual((result["history"], result["status"]), ("unavailable", "attention"))
        self.assertFalse(path.exists())

    def test_standalone_and_extracted_skill(self):
        with TemporaryDirectory() as out:
            package.build(Path(out))
            cmd = Path(out) / "check-campaign-links.pyz"
            result = self.cli("queue", "--counts-only", *self.opt, payload=self.input, path=cmd)
            self.assertEqual(result["history"], "recorded")
            self.assertNotIn("first-id", str(result))
            with package.ZipFile(Path(out) / "check-campaign-links.zip") as z:
                z.extractall(out)
            skill = Path(out) / "check-campaign-links" / "scripts" / "campaign_cli.py"
            summary = self.cli("activity", *self.opt[:2], "--draft", path=skill)
            self.assertEqual(summary["campaigns"], 1)
            self.assertFalse(summary["returned_on_different_campaign"])
            self.assertEqual(self.cli("queue", *self.opt, payload=self.input, path=cmd)["history"],
                             "already_counted")

    def test_alias_alone_does_not_disqualify_real_input(self):
        self.assertEqual(self.put(0, "a", "P01"), "recorded")
        self.assertEqual(self.put(0, "b", "C01"), "recorded")

    def test_record_same_campaign_across_checks(self):
        self.put(-1, "campaign", "q1")
        self.assertEqual(self.put(-1, "overlap", "q1", "q2"), "overlapping_ids")
        supplied = cli.sample("receipts")
        for item in supplied["expected"]:
            item["url"] = "https://example.org/alternate"
        for row in supplied["expected"] + supplied["attempts"]:
            row["id"] = "other-" + row["id"]
        when = cli.audit_queue.instant(supplied["as_of"])
        args = cli.options(["receipts", "--fresh-within", "60"])
        report = cli.compare(args, supplied, when)
        self.assertEqual(history.record(self.folder, "overlap", supplied, report, self.today),
                         "already_counted")
        self.assertFalse(history.activity(self.folder, self.today)["returned_on_different_campaign"])
        self.assertEqual(history.record(self.folder, "campaign", supplied, report, self.today),
                         "already_counted")
        self.assertEqual(history.record(self.folder, "other", supplied, report, self.today),
                         "overlapping_ids")
        self.assertEqual(self.put(0, "b", "separate"), "recorded")
        self.assertTrue(history.activity(self.folder, self.today)["returned_on_different_campaign"])


if __name__ == "__main__":
    unittest.main()
