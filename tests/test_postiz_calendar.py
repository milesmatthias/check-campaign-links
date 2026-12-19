"""The calendar-day planner is a date-only tool. It cannot check or send posts."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "site/calendar"


@unittest.skipUnless(shutil.which("node"), "Node.js 18+ is needed for the optional calendar tool")
class TestPostizCalendar(unittest.TestCase):
    def js(self, source):
        process = subprocess.run(["node", "--input-type=module", "-e", source],
                                 cwd=BASE, capture_output=True, timeout=20)
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def test_examples(self):
        rows = self.js("""
          import {readFileSync} from 'node:fs';
          import {planPostizDay} from './postiz-day.mjs';
          console.log(JSON.stringify(JSON.parse(readFileSync('cases.json')).map(planPostizDay)));
        """)
        self.assertEqual([x.get("previous", {}).get("coverage") for x in rows], [
            "none", "partial", "partial", "full", "partial", "partial", "unchecked",
            "unchecked", None, None, "unknown", "full", "partial"])
        self.assertEqual(rows[0]["query"], {"startDate": "2027-01-01T03:00:00.000Z",
                                            "endDate": "2027-01-02T02:59:59.999Z"})
        self.assertEqual(rows[0]["previous"]["missing"], [rows[0]["query"]])
        self.assertEqual(rows[1]["previous"]["missing_ms"], 10800999)
        self.assertEqual(rows[2]["previous"]["missing_ms"], 999)
        self.assertEqual([x["duration_minutes"] for x in rows[3:8]], [1380, 1500, 1470, 1380, 1440])
        self.assertEqual(rows[7]["query"]["endDate"], "2026-11-02T03:59:59.999Z")
        self.assertEqual(rows[8]["status"], "skipped_day")
        self.assertEqual(rows[9]["status"], "unknown_zone")
        self.assertEqual(rows[12]["query"]["startDate"], "2026-12-31T07:00:00.000Z")
        self.assertEqual(rows[12]["previous"]["missing_ms"], 3600000)
        for row in rows:
            self.assertEqual(row["rules"], "2026f")
            self.assertIs(row["post_checked"], False)
            self.assertIs(row["retry_authorized"], False)
            if row.get("runtime_clock") in ("disagrees_at_boundaries", "unknown"):
                self.assertEqual(row["status"], "review")

    def test_offsets_and_inclusive_bounds(self):
        rows = self.js("""
          import {planPostizDay} from './postiz-day.mjs';
          const day='2027-01-01', zone='America/Sao_Paulo';
          const bounds = [
            ['2027-01-01T00:00:00-03:00','2027-01-01T23:59:59.999-03:00'],
            ['2027-01-01T02:00:00Z','2027-01-01T03:00:00Z'],
            ['2027-01-01T10:00:00.0Z','2027-01-01T10:00:00.00Z'],
            ['2027-01-02T03:00:00Z','2027-01-03T03:00:00Z'],
            ['2027-01-01T16:00:00+13:00','2027-01-02T16:59:59.999+14:00']
          ];
          console.log(JSON.stringify(bounds.map(([startDate,endDate]) =>
            planPostizDay({day,zone,startDate,endDate}).previous)));
        """)
        self.assertEqual([item["missing_ms"] for item in rows], [0, 86399999, 86399999, 86400000, 0])
        self.assertEqual(len(rows[2]["missing"]), 2)
        self.assertEqual(rows[2]["missing"][0]["endDate"], "2027-01-01T09:59:59.999Z")
        self.assertEqual(rows[2]["missing"][1]["startDate"], "2027-01-01T10:00:00.001Z")

    def test_no_guessing_or_echo(self):
        rows = self.js("""
          import {planPostizDay,zoneNames} from './postiz-day.mjs';
          const day='2027-01-01',zone='UTC';
          const bad=[null,[],{},'private-marker',{day,zone,token:'private-marker'},
            ...['2027-02-29','2026-13-01','2009-12-31','2029-01-01',null,[]].map(day=>({day,zone})),
            ...['ZZ','__proto__','EST','utc','+01:30','America/New_York ','private-marker'].map(zone=>({day,zone})),
            {day:'2010-11-07',zone:'America/St_Johns'}];
          const endDate='2027-01-01T10:00:00Z';
          const previous=[null,{},'','2026-02-29T00:00:00Z','2027-01-01T00:00:00',
            '2027-01-01T00:00:00.0001Z','2027-01-01T00:00:00-00:00',
            '2027-01-01T00:00:00+14:01','2027-01-01T24:00:00Z','2027-01-01T10:00:01Z',
            '2027-01-01T10:00:00Z\\n','private-marker'].map(startDate=>({day,zone,startDate,endDate}));
          previous.push({day,zone,endDate});
          const list=zoneNames(); list.pop();
          console.log(JSON.stringify({bad:bad.map(planPostizDay),prev:previous.map(planPostizDay),zones:zoneNames().length}));
        """)
        self.assertNotIn("private-marker", json.dumps(rows))
        self.assertEqual(rows["zones"], 554)
        self.assertEqual(rows["bad"][-1]["status"], "split_day")
        for item in rows["bad"]:
            self.assertIsNone(item["query"])
            self.assertFalse(item["retry_authorized"])
        for item in rows["prev"]:
            self.assertEqual(item["previous"], {"coverage": "unknown"})
            self.assertEqual(item["status"], "review")

    def test_cli(self):
        for args, code in [(["2028-02-29", "UTC"], 0), (["2027-02-29", "UTC"], 2),
                           (["2027-01-01", "UTC", "missing"], 2),
                           (["2027-01-01", "UTC", "2027-01-01T00:00:00Z", "2027-01-01T23:59:59Z"], 1)]:
            proc = subprocess.run(["node", "postiz-day.mjs", *args], cwd=BASE,
                                  capture_output=True, timeout=8)
            self.assertEqual((proc.returncode, proc.stderr), (code, b""))
            self.assertIs(json.loads(proc.stdout)["retry_authorized"], False)

    def test_clock_disagreement(self):
        result = self.js("""
          import {planPostizDay} from './postiz-day.mjs';
          const day='2026-12-31',zone='America/Vancouver';
          const Native=Intl.DateTimeFormat;
          Intl.DateTimeFormat=class {constructor(locale,o){return new Native(locale,{...o,timeZone:'Etc/GMT+8'});}};
          const old=planPostizDay({day,zone});
          Intl.DateTimeFormat=undefined;
          console.log(JSON.stringify([old,planPostizDay({day,zone})]));
        """)
        self.assertEqual([r["runtime_clock"] for r in result], ["disagrees_at_boundaries", "unknown"])
        self.assertEqual(result[0]["query"], result[1]["query"])
        self.assertEqual([r["status"] for r in result], ["review", "review"])


class TestRules(unittest.TestCase):
    def test_fixed_release(self):
        source = (BASE / "postiz-day.mjs").read_text()
        part = source[source.index("// BEGIN IANA"):source.index("// END IANA")]
        self.assertEqual(hashlib.sha256(part.encode()).hexdigest(), "072e3d8db4de92dcfc4982f2fe9c96bd67f1ef1fa8e612156578a58d5680cac6")
        self.assertIn("IANA 2026f", source)
