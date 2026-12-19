"""Exercise just the one program a directory with no sibling skills can provide."""

import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_timeout_skill import render_timeout, TARGET
from build_calendar_skill import TARGET as CALENDAR


class TimeoutSkill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request = (ROOT / "examples/timeout-attempt.json").read_bytes()
        cls.saved = (ROOT / "examples/timeout-list.json").read_bytes()

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.program = copyfile(TARGET, self.work / TARGET.name)
        self.path = self.work / "request.json"
        self.path.write_bytes(self.request)
        self.normal = ["--attempt", "request.json", "--strict"]

    def invoke(self, data, args, *, full=False):
        cmd = [str(CALENDAR / "audit_calendar.py"), "--scan"] if full else [str(self.program)]
        before = {p.name: p.read_bytes() for p in self.work.iterdir()}
        result = subprocess.run([sys.executable, "-I", "-B", "-S", *cmd, *args], cwd=self.work,
                                input=data, capture_output=True, timeout=10)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.work.iterdir()})
        self.assertEqual(result.stderr, b"")
        r = json.loads(result.stdout)
        self.assertIs(r["retry_authorized"], False)
        self.assertEqual(r["decision"], "hold_retry")
        self.assertNotIn(b"example.org", result.stdout)
        self.assertNotIn(b"do-not-echo", result.stdout)
        return result.returncode, r

    def check_both(self, data, *args):
        flags = self.normal + list(args)
        result = self.invoke(data, flags)
        self.assertEqual(result[0], 1)
        self.assertEqual(result, self.invoke(data, flags, full=True))
        return result[1]

    def test_shared_source_and_size(self):
        self.assertEqual(self.program.read_bytes(), render_timeout())
        self.assertLessEqual(self.program.stat().st_size, 24 * 1024)
        self.assertIn((ROOT / "LICENSE").read_bytes().strip(), self.program.read_bytes())

    def test_same_report_on_full_list_cli_and_counts(self):
        plain = self.check_both(self.saved)
        self.assertEqual([t["possible_rows"] for t in plain["targets"]], [1, 1, 1, 2, 0])
        self.assertEqual(plain, self.check_both("📋 Posts:\r\n".encode() + self.saved))
        private = self.check_both(self.saved, "--counts-only", "--as-of", "2027-01-14T20:04:00Z")
        self.assertEqual(private["time_basis"], "supplied")
        self.assertTrue(all("records" not in t for t in private["targets"]))
        self.assertNotIn("X3", json.dumps(private))
        self.assertEqual(private["totals"], plain["totals"])
        code, report = self.invoke(self.saved, self.normal[:-1])
        self.assertEqual((code, report), (0, plain))

    def test_tool_version_and_truncated_time(self):
        target = json.loads(self.request)["posts"][0]
        row = dict(id="P1", content=target["value"][0]["content"], integrationId=target["integration"]["id"],
                   platform="bluesky", publishDate="2027-01-14T20:00:00", state="QUEUE")
        payload = {"output": {"posts": [row]}}
        for version, absent in [("2.24.0", ["error", "note"]), ("2.26.2", ["note"]), ("2.30.0", [])]:
            if "error" not in absent:
                row["error"] = None
            if "note" not in absent:
                row["note"] = None
            data = json.dumps(payload).encode()
            result = self.check_both(data, "--postiz-tool", "--postiz-version", version)
            self.assertEqual(result["targets"][0]["records"][0]["time"], "same_second")
            for field in absent:
                self.assertIn(field, result["unavailable_fields"])
            if absent:
                self.assertEqual(self.invoke(data, self.normal + ["--postiz-tool"])[0], 2)
            else:
                self.check_both(data, "--postiz-tool")

    def test_stale_list_missing_and_conflicting_ids(self):
        stale = self.check_both(self.saved, "--as-of", "2001-01-01T00:00:00Z", "--fresh-within", "60")
        self.assertEqual(stale["status"], "unusable_time")
        self.assertNotIn("targets", stale)
        empty = self.check_both(b'{"posts":[]}')
        self.assertTrue(all(t["finding"] == "no_candidate_in_list" for t in empty["targets"]))
        rows = json.loads(self.saved)["posts"]
        rows.append(dict(rows[0], content="different", state="PUBLISHED", publishDate="2027-01-02T00:00:00Z"))
        both = self.check_both(json.dumps({"posts": rows}).encode())["targets"][0]
        self.assertEqual(both["signals"]["ambiguous_saved_id"], 2)
        self.assertGreaterEqual(both["unresolved_rows"], 1)

    def test_invalid_inputs_never_fall_back_to_list_only(self):
        for args in ([], ["--strict"], ["--attempt", "do-not-echo"], self.normal * 2,
                     self.normal + ["--postiz-version", "2.26.2"], self.normal + ["--fresh-within", "12"],
                     self.normal + ["--postiz-tool", "--postiz-version", "2.26.2", "--postiz-version", "2.26.2"],
                     self.normal + ["--candidate", "do-not-echo"], self.normal + ["--as-of", ""]):
            self.assertEqual(self.invoke(self.saved, args)[0], 2)
        for data in (b'{"posts":[],"posts":[]}', b'{"posts":[NaN]}', b"do-not-echo", b"\xff", b"{}"):
            self.assertEqual(self.invoke(data, self.normal)[0], 2)
            self.path.write_bytes(data)
            self.assertEqual(self.invoke(self.saved, self.normal)[0], 2)
            self.path.write_bytes(self.request)

    def test_combined_two_mebibyte_limit(self):
        size = 2 * 1024 * 1024
        data = self.saved.ljust(size - len(self.request))
        self.assertEqual(self.invoke(data, self.normal)[0], 1)
        self.assertEqual(self.invoke(data + b" ", self.normal)[0], 2)
        self.path.write_bytes(self.request.ljust(size + 1))
        self.assertEqual(self.invoke(b"{}", self.normal)[0], 2)


if __name__ == "__main__":
    unittest.main()
