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

    def verify(self, *args, code=0, raw=None):
        """Treat the repository adapter as the reference. Do not echo sensitive values."""
        data = json.dumps(self.posts).encode() if raw is None else raw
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

    def test_small_scan_is_self_contained_and_reproducible(self):
        src = self.skill / "scan_queue.py"
        self.assertEqual(src.read_bytes(), build.render_scan())
        self.assertLess(len(src.read_bytes()), 30_000)
        self.assertIn((ROOT / "LICENSE").read_bytes().strip(), src.read_bytes())
        with TemporaryDirectory() as blank:
            standalone = Path(blank) / src.name
            copyfile(src, standalone)
            rows = [{"id": k, "content": "Keep PRIVATE", "platform": "x", "integrationId": "privateAcct",
                     "state": "QUEUE", "publishDate": "2026-12-19T10:" + minute + ":00",
                     "error": None, "note": None} for k, minute in (("P1", "00"), ("P2", "07"))]
            command = [sys.executable, "-I", "-B", "-S", str(standalone)]
            partial = ["--postiz-tool", "--within-minutes", "10", "--repeat-days", "7", "--strict"]
            data = json.dumps({"output": {"posts": rows}}).encode()
            for option in ([], ["--counts-only"]):
                small = subprocess.run(command + partial + option, input=data, capture_output=True, cwd=blank, timeout=5)
                complete = subprocess.run(command[:4] + [str(self.skill / "audit_calendar.py"), "--scan"]
                                          + partial + option, input=data, capture_output=True, cwd=blank, timeout=5)
                self.assertEqual((small.returncode, complete.returncode), (1, 1))
                self.assertEqual(small.stdout, complete.stdout)
                self.assertEqual(small.stderr, b"")
                self.assertNotIn(b"PRIVATE", small.stdout)
                self.assertNotIn(b"privateAcct", small.stdout)
                if option:
                    self.assertNotIn(b"P1", small.stdout)
                else:
                    self.assertEqual(json.loads(small.stdout)["groups"]["nearby_times"], [["P1", "P2"]])
            self.assertEqual(list(Path(blank).iterdir()), [standalone])

    def test_small_scan_never_substitutes_for_a_file_check(self):
        script = self.skill / "scan_queue.py"
        private = "PRIVATE.csv"
        for flags in ([private], ["--attempt", private], ["--candidate", private], ["--previous", private],
                      ["--id-map", private], ["--as-of", ""], ["--fresh-within", "15"],
                      ["--repeat-days", "91"], ["--postiz-tool", "--postiz-list"]):
            p = subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *flags],
                               cwd=self.temp, input=b'{"posts":[]}', capture_output=True, timeout=5)
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stderr, b"")
            self.assertNotIn(b"PRIVATE", p.stdout)
            self.assertFalse(json.loads(p.stdout)["retry_authorized"])
            self.assertEqual(json.loads(p.stdout)["status"], "invalid")

    def test_regeneration_and_isolated_demo(self):
        self.assertEqual({p.name for p in self.skill.iterdir()}, {"SKILL.md", "LICENSE.txt", "audit_calendar.py", "scan_queue.py"})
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

    def test_postiz_list_uses_only_an_exact_heading_and_known_fields(self):
        for row in self.posts["posts"]:
            row.update(releaseId=None, intervalInDays=None, group="PRIVATE", creationMethod="API",
                       tags=[{"tag": {"name": "PRIVATE"}}], settings='{"label":"PRIVATE"}')
            row["integration"]["picture"] = "PRIVATE"
        body = json.dumps(self.posts).encode()
        banner = "📋 Posts:".encode()
        for head in (b"", banner+b"\n", banner+b"\r\n", b"\xef\xbb\xbf"+banner+b"\n"):
            self.assertEqual(self.verify(raw=head+body, code=2)["status"], "invalid")
            report = self.verify("--postiz-list", "--strict", raw=head+body, code=1)
            self.assertEqual(report["counts"], {"hold":3, "match":1, "review":0})
            self.assertFalse(report["replies_checked"])
        for bad in (b"PRIVATE\n"+body, body+b"\nPRIVATE", banner+b"\n"+banner+b"\n"+body,
                    b'{"posts":[],"posts":[]}', b'{"posts":[],"extra":"PRIVATE"}',
                    body.replace(b'"tags":', b'"unexpected":'), b"\xff"):
            self.assertEqual(self.verify("--postiz-list", raw=bad, code=2)["status"], "invalid")

    def test_postiz_list_provider_evidence_prevents_clean_match(self):
        row = next(p for p in self.posts["posts"] if p["id"]=="P03")
        for field, value, reason in (("error","PRIVATE","provider_error"), ("note","PRIVATE","provider_note"),
                                     ("releaseId","PRIVATE","publication_reference"),
                                     ("releaseURL","PRIVATE","publication_reference"),
                                     ("actualDate","PRIVATE","recurrence_needs_review"),
                                     ("intervalInDays",7,"recurrence_needs_review")):
            row[field] = value
            result = self.verify("--postiz-list", "--strict", code=1)
            self.assertEqual(result["exceptions"][reason], ["P03"])
            self.assertEqual(result["ids_by_decision"]["review"], ["P03"])
            self.assertEqual(result["counts"]["hold"],3)
            row.pop(field)

    def test_postiz_list_corrections_compare_provider_evidence(self):
        row = next(p for p in self.posts["posts"] if p["id"]=="P03")
        row.update(releaseId="PRIVATE", releaseURL="PRIVATE")
        body = "📋 Posts:\n".encode()+json.dumps(self.posts).encode()
        self.older.write_bytes(body)
        self.assertEqual(self.verify("--postiz-list", *self.previous)["exceptions"]["publication_reference"],["P03"])
        for field in ("releaseURL","releaseId"):
            del row[field]
        result = self.verify("--postiz-list", *self.previous)
        self.assertEqual(result["exceptions"]["prior_publication_evidence"],["P03"])
        self.assertIn("P03",result["recheck"]["changes"]["still_flagged"])
        self.assertEqual(result["recheck"]["changes"]["no_longer_flagged"], [])
        self.older.write_bytes(json.dumps(self.posts).encode())
        result = self.verify("--postiz-list", *self.previous, raw=body)
        self.assertEqual(result["recheck"]["changes"]["newly_flagged"], ["P03"])

    def test_prior_published_state_prevents_silent_clearance(self):
        self.calendar.write_text("id,account,provider,at,text\n"
            "single,coffee_x,x,2026-12-19T14:00:00Z,PRIVATE\n")
        row = {"id":"single","integration":{"id":"coffee_x","providerIdentifier":"x"},
               "content":"PRIVATE","state":"QUEUE","publishDate":"2026-12-19T14:00:00Z"}
        self.posts = {"posts":[row]}
        self.assertEqual(self.verify("--postiz-list","--strict")["status"], "checked")
        for old in (dict(row,state="PUBLISHED"), dict(row,releaseId="PRIVATE")):
            self.older.write_bytes(json.dumps({"posts":[old]}).encode())
            result = self.verify("--postiz-list","--strict",*self.previous,code=1)
            self.assertEqual(result["exceptions"],{"prior_publication_evidence":["single"]})
            self.assertEqual(result["ids_by_decision"]["review"],["single"])
        self.older.write_bytes(json.dumps({"posts":[dict(row,note="PRIVATE")]}).encode())
        cleared = self.verify("--postiz-list","--strict",*self.previous)
        self.assertEqual(cleared["recheck"]["changes"]["no_longer_flagged"],["single"])

    def test_postiz_list_repeat_and_unclaimed_rows_stay_visible(self):
        row = next(p for p in self.posts["posts"] if p["id"]=="P03")
        row["intervalInDays"] = 3
        self.posts["posts"].extend([dict(row), dict(row,id="PRIVATE",state="PUBLISHED",releaseId="PRIVATE")])
        result = self.verify("--postiz-list", "--counts-only", "--strict", code=1)
        self.assertEqual(result["other_ids_with_provider_flags"], 1)
        self.assertEqual(result["saved_rows_outside_approval_list"], 1)
        self.assertEqual(result["exceptions"]["duplicate_saved_id"],1)
        self.assertEqual(result["exceptions"]["recurrence_needs_review"],1)
        self.assertNotIn("P0", json.dumps(result))
        self.assertNotIn("ids_by_decision",result)

    def test_cross_id_publication_is_review_only(self):
        row = self.posts["posts"][0]
        extra = dict(row, id="PRIVATE", publishDate="2026-12-19T15:00:00Z")
        for signal in ({"state":"PUBLISHED"}, {"releaseId":"PRIVATE"}, {"releaseURL":"PRIVATE"}):
            self.posts["posts"] = [row,dict(extra, **signal)]
            result = self.verify("--postiz-list", "--strict",code=1)
            self.assertEqual(result["exceptions"]["possible_publication_under_other_id"], ["P03"])
            self.assertIn("P03",result["ids_by_decision"]["review"])
            self.assertIn("unproven",result["possible_publication"])
            self.assertEqual(result["saved_rows_outside_approval_list"], 1)
            counts = self.verify("--postiz-list", "--counts-only")
            self.assertEqual(counts["exceptions"]["possible_publication_under_other_id"], 1)
            self.assertNotIn("P03",json.dumps(counts))

    def test_prior_cross_id_signal_survives_disappearance(self):
        row = self.posts["posts"][0]
        self.older.write_bytes(json.dumps({"posts":[row,dict(row,id="PRIVATE",state="PUBLISHED")]}).encode())
        result = self.verify("--postiz-list", *self.previous)
        self.assertEqual(result["exceptions"]["possible_publication_under_other_id"], ["P03"])
        self.assertIn("P03",result["recheck"]["changes"]["still_flagged"])
        self.assertEqual(result["saved_rows_outside_approval_list"],0)
        self.assertEqual(result["other_ids_with_provider_flags"],0)

    def test_published_evidence_cannot_transfer_between_rows(self):
        row = self.posts["posts"][0]
        extra = dict(row,id="PRIVATE",state="PUBLISHED")
        for delta in ({"content":"PRIVATE"}, {"publishDate":"2026-12-19T15:00:01Z"},
                      {"publishDate":"unknown"}, {"integration":dict(row["integration"], id="other")},
                      {"integration":dict(row["integration"], providerIdentifier="other")}, {"state":"QUEUE"},
                      {"state":"DRAFT","note":"PRIVATE"},{"state":"ERROR","error":"PRIVATE"}):
            # The other occurrence of the same extra ID matches but has no publication signal.
            self.posts["posts"] = [row,dict(extra,**delta),dict(extra,state="QUEUE")]
            result = self.verify("--postiz-list")
            self.assertNotIn("possible_publication_under_other_id",result["exceptions"])
            self.assertNotIn("possible_publication", result)
            self.assertEqual(result["ids_by_decision"]["match"],["P03"])
            self.assertEqual(result["saved_rows_outside_approval_list"],2)

    def test_overlapping_publication_only_marks_unassigned_ids(self):
        row = self.posts["posts"][0]
        extra = dict(row,id="P02",state="PUBLISHED")
        self.posts["posts"].append(extra)
        result = self.verify("--postiz-list")
        self.assertNotIn("possible_publication", result)
        self.assertEqual(result["ids_by_decision"]["match"],["P03"])

    def test_postiz_list_missing_reply_is_not_an_empty_reply(self):
        self.calendar.write_text("id,account,provider,at,text,group\n"
            "parent,coffee_x,x,2026-12-19T14:00:00Z,See reply,g\n"
            "child,coffee_x,x,2026-12-19T14:01:00Z,PRIVATE,g\n")
        self.posts = {"posts":[{"id":"parent","integration":{"id":"coffee_x","providerIdentifier":"x"},
                      "content":"See reply","state":"QUEUE","publishDate":"2026-12-19T14:00:00Z"}]}
        result = self.verify("--postiz-list","--strict",code=1)
        self.assertFalse(result["replies_checked"])
        self.assertEqual(result["exceptions"], {"missing_saved_id":["child"], "dependent_row_needs_review":["parent"]})
        self.assertEqual(result["ids_by_decision"], {"review":["child"], "hold":["parent"], "match":[]})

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
