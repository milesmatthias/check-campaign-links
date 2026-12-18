"""Test the flat copy with only the files a top-level catalog can carry."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_calendar_skill as build


class CalendarSkill(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.temp = Path(work.name)
        self.skill = self.temp / "skill"
        self.skill.mkdir()
        for file in build.TARGET.iterdir():
            if file.is_file():
                copyfile(file, self.skill / file.name)
        self.calendar = self.temp / "approved schedule.csv"
        self.calendar.write_bytes((build.EXAMPLES / "approved.csv").read_bytes())
        self.older = self.temp / "previous.json"
        self.older.write_bytes((build.EXAMPLES / "postiz-list.json").read_bytes())
        self.posts = json.loads(self.older.read_bytes())
        self.time = "2026-12-17T18:15:00Z"
        self.previous = ["--previous", str(self.older), "--previous-as-of", "2026-12-17T18:10:00Z"]

    def verify(self, *args, code=0):
        """Treat the repository adapter as the reference. Do not echo sensitive values."""
        data = json.dumps(self.posts).encode()
        before = {p:p.read_bytes() for p in self.temp.rglob("*") if p.is_file()}
        command = [str(self.calendar), "--as-of", self.time, *args]

        def invoke(path):
            result = subprocess.run([sys.executable, "-I", "-B", "-S", str(path), *command],
                                    cwd=self.temp, input=data, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, code, result.stdout[:150])
            self.assertFalse(result.stderr)
            for hidden in [b"coffee_x", b"tea_x", b"example.org", b"Gift cards", b"PRIVATE",
                           b"approved schedule", b"previous.json"]:
                self.assertNotIn(hidden, result.stdout)
            return json.loads(result.stdout)

        result = invoke(self.skill / "audit_calendar.py")
        self.assertEqual(result, invoke(build.EXAMPLES / "audit_calendar.py"))
        self.assertFalse(result["retry_authorized"])
        self.assertEqual(before, {p:p.read_bytes() for p in self.temp.rglob("*") if p.is_file()})
        return result

    def test_regeneration_and_isolated_demo(self):
        self.assertEqual({p.name for p in self.skill.iterdir()}, {"SKILL.md", "LICENSE.txt", "audit_calendar.py"})
        script = self.skill / "audit_calendar.py"
        self.assertEqual(script.read_bytes(), build.render())
        self.assertEqual((self.skill / "LICENSE.txt").read_bytes(), (ROOT / "LICENSE").read_bytes())
        # Emulate a directory that keeps only the program. No references, siblings or local package.
        with TemporaryDirectory() as blank:
            flat = Path(blank) / script.name
            copyfile(script, flat)
            output = subprocess.check_output([sys.executable, "-I", "-B", "-S", str(flat), "--demo"],
                                             cwd=blank, stdin=subprocess.DEVNULL, timeout=5)
            self.assertEqual(list(Path(blank).iterdir()), [flat])
        self.assertEqual(json.loads(output), {"example": True, **self.verify()})

    def test_recheck_same_calendar(self):
        rows = {p["id"]:p for p in self.posts["posts"]}
        rows["P02"]["integration"]["id"] = "coffee_x"
        rows["P03"]["publishDate"] = "2026-12-19T10:05:00-05:00"
        self.posts["posts"].reverse()
        report = self.verify(*self.previous, "--strict", code=1)
        self.assertEqual(report["recheck"]["changes"], {
            "no_longer_flagged":["P02"], "newly_flagged":["P03"],
            "still_flagged":["P01","P04"], "matched_both":[]})
        summary = self.verify(*self.previous, "--counts-only")
        self.assertEqual(summary["recheck"]["changes"]["no_longer_flagged"],1)
        self.assertNotIn("P0", json.dumps(summary))

    def test_damaged_or_out_of_order_prior_export(self):
        for args in (self.previous[:2], self.previous[2:], self.previous[:-1]+[self.time],
                     self.previous[:-1]+["2026-12-17T18:18:00Z"]):
            self.assertEqual(self.verify(*args, code=2)["status"], "invalid")
        self.older.write_bytes(b'{"posts":[],"posts":[]}')
        self.assertEqual(self.verify(*self.previous, code=2)["status"], "invalid")
        self.older.write_bytes(b" " * (2 * 1024 * 1024) + b'{"posts":[]}')
        self.assertEqual(self.verify(*self.previous, code=2)["status"], "invalid")

    def test_provider_evidence_in_either_file(self):
        self.posts["posts"][0]["releaseURL"] = "PRIVATE"
        self.assertEqual(self.verify(code=2)["status"], "invalid")
        earlier = self.older.read_bytes()
        self.older.write_text(json.dumps(self.posts))
        self.posts = json.loads(earlier)
        self.assertEqual(self.verify(*self.previous, code=2)["status"], "invalid")

    def test_clock_is_operator_selected(self):
        self.time = "2000-01-01T00:00:00Z"
        self.assertEqual(self.verify("--fresh-within","5",code=1)["status"], "unusable_time")
        now = datetime.now(timezone.utc).replace(microsecond=0)
        self.time = now.isoformat()
        future = (now+timedelta(days=1)).isoformat()
        self.calendar.write_text("id,account,provider,at,text\nOK,coffee_x,x,"+future+",PRIVATE\n")
        self.posts = {"posts":[{"id":"OK", "integration":{"id":"coffee_x","providerIdentifier":"x"},
                                "content":"PRIVATE", "state":"QUEUE", "publishDate":future}]}
        self.assertEqual(self.verify("--fresh-within","5","--strict")["status"],"checked")
        self.calendar.write_text(self.calendar.read_text().replace(future,self.time))
        self.assertEqual(self.verify("--fresh-within","5",code=1)["status"],"time_passed")

    def test_extra_copy_and_unknown_ids(self):
        self.posts["posts"].append(dict(self.posts["posts"][0], id="extra"))
        self.posts["posts"].append(dict(self.posts["posts"][0]))
        report = self.verify("--strict", code=1)
        self.assertEqual(report["saved_rows_outside_approval_list"],1)
        self.assertEqual(report["exceptions"]["duplicate_saved_id"],["P03"])
        self.calendar.write_bytes(self.calendar.read_bytes().replace(b"P04,",b"P01,"))
        self.assertEqual(self.verify("--strict",code=2)["status"],"invalid")


if __name__ == "__main__":
    unittest.main()
