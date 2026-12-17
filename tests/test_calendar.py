"""Realistic file boundaries with invented posts. No network or real account data."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
CALENDAR = (EXAMPLES / "approved.csv").read_bytes()
POSTS = (EXAMPLES / "postiz-list.json").read_bytes()


def run(*flags, calendar=CALENDAR, posts=POSTS, code=0):
    with TemporaryDirectory() as directory:
        filename = Path(directory) / "local calendar.csv"
        filename.write_bytes(calendar)
        result = subprocess.run(
            [sys.executable, "-B", str(EXAMPLES / "audit_calendar.py"), str(filename),
             "--as-of", "2026-12-17T18:15:00Z", *flags],
            cwd=directory, input=posts, capture_output=True, timeout=5,
        )
    if result.returncode != code or result.stderr:
        raise AssertionError((result.returncode, result.stderr[:300]))
    report = json.loads(result.stdout)
    if report["retry_authorized"] is not False:
        raise AssertionError("Unexpected retry authorization")
    for marker in [b"local calendar", b"coffee_x", b"tea_x", b"example.org", b"Gift cards", b"PRIVATE"]:
        if marker in result.stdout:
            raise AssertionError("Unexpected input in report")
    return report


class Calendar(unittest.TestCase):
    def test_two_files_and_stable_ids(self):
        data = json.loads(POSTS)
        result = run("--strict", code=1)
        self.assertEqual(result["ids_by_decision"], {
            "hold": ["P01", "P02", "P04"], "review": [], "match": ["P03"],
        })
        self.assertEqual(result["exceptions"]["expected_url_absent"], ["P01"])
        self.assertEqual(result["exceptions"]["different_account"], ["P02"])
        self.assertEqual(result["exceptions"]["changed_link_or_wrapper"], ["P04"])
        data["posts"].reverse()
        self.assertEqual(result, run(posts=json.dumps(data).encode()))

    def test_repaired_export_and_multiline_text(self):
        data = json.loads(POSTS)
        rows = {p["id"]: p for p in data["posts"]}
        rows["P01"]["content"] += " https://example.org/menu?utm_campaign=winter"
        rows["P02"]["integration"]["id"] = "coffee_x"
        rows["P04"]["content"] = rows["P04"]["content"].replace("fall", "winter")
        result = run("--strict", posts=json.dumps(data).encode())
        self.assertEqual(result["status"], "checked")
        self.assertEqual(result["counts"]["match"], 4)

    def test_counts_only_and_utf8_bom(self):
        summary = run("--counts-only", calendar=b"\xef\xbb\xbf" + CALENDAR)
        self.assertEqual(summary["counts"], {"match": 1, "review": 0, "hold": 3})
        self.assertNotIn("P0", json.dumps(summary))

    def test_ambiguous_batch_never_matched_by_text(self):
        data = json.loads(POSTS)
        data["posts"].append(deepcopy(data["posts"][0]))
        result = run(posts=json.dumps(data).encode())
        self.assertEqual(result["ids_by_decision"]["review"], ["P03"])
        result = run(posts=b'{"posts":[]}')
        self.assertEqual(result["counts"]["review"], 4)

    def test_bad_calendar(self):
        for bad in [
            CALENDAR.replace(b"P02,", b","),
            CALENDAR.replace(b"P02,", b"P01,"),
            CALENDAR.replace(b"id,account", b"id,id"),
            CALENDAR.replace(b"account,", b""),
            CALENDAR.replace(b"text,url", b"text,PRIVATE"),
            CALENDAR + b'P05,"PRIVATE',
            b"\xff",
        ]:
            self.assertEqual(run(calendar=bad, code=2)["status"], "invalid")

    def test_conflicting_or_extra_fields(self):
        for field in ("note", "releaseURL", "error", "unexpected"):
            d = json.loads(POSTS)
            d["posts"][0][field] = "PRIVATE"
            self.assertEqual(run(posts=json.dumps(d).encode(), code=2)["status"], "invalid")
        self.assertEqual(run(posts=b'{"posts":[],"posts":[]}', code=2)["status"], "invalid")

    def test_oversized_pair(self):
        too_big = b" " * (2 * 1024 * 1024 - len(CALENDAR)) + POSTS
        self.assertEqual(run(posts=too_big, code=2)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
