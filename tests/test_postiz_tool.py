"""Synthetic structured outputs from Postiz's agent tool. No accounts or network."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "check-campaign-links" / "scripts"))
from queue_scan import scan_tool

WHEN = "2027-01-08T09:00:00"
OBSERVED = "2027-01-07T09:00:00Z"
NOW = datetime(2027, 1, 7, 9, 3, tzinfo=timezone.utc)


def row(key, **changes):
    item = {"id": key, "integrationId": "privateID", "platform": "bluesky", "integrationName": "privateLabel",
            "group": "privateGroup", "integrationPicture": "https://example.org/invisible",
            "settings": {"privateSetting": "ignored"}, "content": "privateCopy", "state": "QUEUE",
            "publishDate": WHEN, "error": None, "note": None}
    return {**item, **changes}


def saved(*posts):
    return {"output": {"posts": list(posts)}}


class AgentExport(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)

    def run_local(self, obj, *args, code=1, packaged=False):
        data = obj if type(obj) is bytes else json.dumps(obj).encode()
        original = {f: f.read_bytes() for f in self.cwd.iterdir()}
        paths = ["campaign.py"] if packaged else ["examples/audit_calendar.py", "skills/audit-postiz-queue/audit_calendar.py"]
        results = []
        for name in paths:
            p = subprocess.run([sys.executable, "-I", "-B", "-S", ROOT / name, *args, "--strict"],
                               input=data, capture_output=True, timeout=8, cwd=self.cwd)
            self.assertEqual(p.returncode, code, p.stdout[:100])
            self.assertFalse(p.stderr)
            self.assertNotIn(b"private", p.stdout)
            self.assertNotIn(b"example.org", p.stdout)
            results.append(json.loads(p.stdout))
        self.assertFalse(results[0]["retry_authorized"])
        self.assertTrue(all(x == results[0] for x in results))
        self.assertEqual(original, {f: f.read_bytes() for f in self.cwd.iterdir()})
        return results[0]

    def test_weekly_list_counts_rows_and_separates_the_queued_pair(self):
        raw = (ROOT / "examples" / "postiz-weekly.json").read_bytes()
        scan = self.run_local(raw, "--scan")
        self.assertEqual(scan["state_counts"]["PUBLISHED"], 2)
        self.assertEqual(scan["excluded_from_comparison"], {"recurring_post": ["weekly"]})
        self.assertEqual(scan["groups"], {"repeated_queued_text": [["menu-a", "menu-b"]]})
        self.assertFalse(scan["delivery_verified"])
        self.assertEqual(self.run_local("📋 Posts:\n".encode("utf-8") + raw, "--scan"), scan)

    def test_missing_note_from_an_old_tool_stays_visible_on_a_marked_copy(self):
        original = saved(row("a"), row("b", error="privateError"))
        for item in original["output"]["posts"]:
            del item["note"], item["integrationPicture"]
        with self.assertRaises(ValueError):
            scan_tool(original, False, None, NOW)
        marked = saved(*(dict(item, note="unavailable in source") for item in original["output"]["posts"]))
        scan = self.run_local(marked, "--scan", "--postiz-tool")
        self.assertEqual(scan, self.run_local(marked, "scan", packaged=True))
        self.assertEqual(scan["exceptions"]["provider_note"], ["a", "b"])
        self.assertEqual(scan["exceptions"]["provider_error"], ["b"])
        self.assertEqual(scan["groups"]["repeated_queued_text"], [["a", "b"]])
        self.assertEqual(scan["status"], "attention")
        self.assertNotIn("unavailable in source", json.dumps(scan))
        self.assertNotIn("note", original["output"]["posts"][0])

    def test_handoff_with_and_without_outer_output(self):
        data = saved(row("A"), row("B", publishDate="2027-01-08T09:30:00"),
                     row("C", content="privateOther"), row("D", integrationId="separate"),
                     row("E", platform="threads"), row("F", state="PUBLISHED"))
        result = self.run_local(data, "--scan", "--postiz-tool")
        self.assertEqual(result, self.run_local(data["output"], "--scan", "--postiz-tool"))
        self.assertEqual(result, self.run_local(data, "scan", packaged=True))
        self.assertEqual(result["queued_ids_to_review"], ["A", "B", "C"])
        self.assertEqual(result["groups"], {"repeated_queued_text": [["A","B"]], "same_time": [["A","C"]],
                                             "possible_prior_publication": [["A","B","F"]]})
        self.assertEqual(result["source_format"], "postsListTool")
        self.assertFalse(result["approvals_checked"] or result["replies_checked"] or result["delivery_verified"])

    def test_agent_timestamp_is_not_a_general_timezone_guess(self):
        data = saved(row("A"))
        self.run_local(data, "--scan", code=2)
        self.run_local(data, "--postiz-tool", "--postiz-list", "--scan", code=2)
        self.run_local(data, "--scan", "--postiz-tool", code=0)
        for value in [WHEN+"Z", WHEN+"-00:00", WHEN+"-04:00", WHEN[:16], "2027-02-31T15:00:00",
                      "2027-01-08T24:55:00", "", None, False]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                scan_tool(saved(row("A", publishDate=value)), False, None, NOW)
        nested = {"posts":[dict(id="A", content="x", state="QUEUE", publishDate=WHEN,
                                integration={"id":"abc", "providerIdentifier":"x"})]}
        self.assertIn("unconfirmed_time", self.run_local(nested, "--scan")["exceptions"])
        self.run_local(nested, "--scan", "--postiz-tool", code=2)

    def test_no_silent_loss_of_delivery_flags(self):
        data = saved(row("A", error="privateError"), row("B", note="privateNote"),
                     row("C", state="ERROR"), row("D", state="PUBLISHED", note="privateReply"),
                     row("E", state="DRAFT"))
        result = self.run_local(data, "--scan", "--postiz-tool")
        self.assertEqual(result["exceptions"]["provider_error"], ["A"])
        self.assertEqual(result["state_counts"], {"QUEUE":2, "DRAFT":1, "ERROR":1, "PUBLISHED":1, "OTHER":0})
        self.assertEqual(result["exceptions"]["provider_note"], ["B","D"])
        self.assertEqual(result["exceptions"]["provider_notice"], ["D"])
        self.assertEqual(result["exceptions"]["check_delivery_state"], ["C"])
        self.assertNotIn("E", result["other_ids_to_review"])
        counts = self.run_local(data, "scan", "--counts-only", packaged=True)
        self.assertEqual(counts["other_ids_to_review"], 2)
        self.assertEqual(counts["groups"]["possible_prior_publication"], 1)

    def test_summary_can_explain_nonqueued_warnings_without_second_read(self):
        data = saved(row("A", content="  "), row("B", content="\u200b"), row("C", state="ERROR", error="private"),
                     row("D", note="private"), row("D", state="DRAFT"))
        result = self.run_local(data, "--scan", "--postiz-tool")
        self.assertEqual(result["exceptions"]["blank_copy"], ["A"])
        self.assertEqual(result["exceptions"]["unsupported_copy"], ["B"])
        self.assertEqual(result["exceptions"]["provider_error"], ["C"])
        self.assertEqual(result["exceptions"]["provider_note"], ["D"])
        self.assertEqual(result["excluded_from_comparison"]["ambiguous_saved_id"], ["D"])
        self.assertEqual(sum(result["state_counts"].values()), 5)

    def test_redaction_and_missing_status_have_different_effects(self):
        item = row("A")
        for key in ("settings", "integrationPicture", "group", "integrationName"):
            del item[key]
        self.assertEqual(scan_tool(saved(item), False, None, NOW)["status"], "checked")
        for key in item:
            partial = {k:v for k,v in item.items() if k!=key}
            with self.subTest(missing=key), self.assertRaises(ValueError):
                scan_tool(saved(partial), False, None, NOW)
        for part in ({"state":"UNKNOWN"}, {"note":[]}, {"error":True}, {"group":5},
                     {"integrationId":None}, {"platform":""}, {"id":"bad\nid"}, {"integrationPicture":False},
                     {"integrationName":None}, {"integration":{}}, {"releaseURL":"outside"}):
            with self.subTest(part=part), self.assertRaises(ValueError):
                scan_tool(saved(row("A", **part)), False, None, NOW)
        self.run_local(b'{"output":{"posts":[]},"output":{"posts":[]}}', "--scan", "--postiz-tool", code=2)
        self.run_local({**saved(row("A")), "isError":True}, "--scan", "--postiz-tool", code=2)
        self.run_local(saved(), "--scan", "--postiz-tool", code=1)

    def test_time_limits_and_duplicate_ids(self):
        data = {**saved(row("A"), row("B", content="other", publishDate="2027-01-08T09:30:00")),
                "as_of": OBSERVED, "within_minutes":31}
        self.assertEqual(scan_tool(data, False, 3, NOW)["groups"]["nearby_times"], [["A","B"]])
        self.assertEqual(scan_tool(data, False, 2, NOW)["status"], "unusable_time")
        edge = scan_tool({**data, "within_minutes":30}, False, 3, NOW)
        self.assertEqual(edge["status"], "attention")
        self.assertEqual(edge["groups"], {"gap_precision_unknown":[["A","B"]]})
        self.assertEqual(scan_tool({**data, "within_minutes":29}, False, 3, NOW)["status"], "checked")
        for bad in [{"within_minutes":True},{"within_minutes":0},{"within_minutes":1441},
                    {"as_of":WHEN},{"as_of":None},{"output":saved(row("A"))}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                scan_tool({**data, **bad}, False, None, NOW)
        with self.assertRaises(ValueError):
            scan_tool(saved(row("A")), False, 1, NOW)
        result = scan_tool(saved(row("A"), row("A")), False, None, NOW)
        self.assertEqual(result["excluded_from_comparison"], {"ambiguous_saved_id":["A"]})
        self.run_local(saved(row("A")), "scan", "--history", "test", "--campaign", "sample",
                       "--fresh-within", "5", packaged=True, code=2)

    def test_midnight_gap_straddles_the_minimum_when_seconds_are_truncated(self):
        source = saved(row("A", publishDate="2027-01-07T23:59:00"),
                       row("B", publishDate="2027-01-08T00:00:00", content="other"))
        cli = self.run_local(source, "--scan", "--postiz-tool", "--within-minutes", "1")
        self.assertEqual(cli["groups"], {"gap_precision_unknown":[["A","B"]]})
        self.assertEqual(cli, self.run_local({**source,"within_minutes":1}, "scan", packaged=True))

    def test_fractional_approval_preserves_publication_evidence(self):
        calendar = self.cwd / "private.csv"
        calendar.write_text("id,account,provider,at,text\nA,privateID,bluesky,2027-01-08T09:00:00.900Z,privateCopy\n")
        args = (str(calendar), "--postiz-tool", "--as-of", OBSERVED)
        value = self.run_local(saved(row("A"), row("B",state="PUBLISHED")), *args)
        self.assertEqual(value["counts"]["review"], 1)
        self.assertIn("time_precision_unverified",value["exceptions"])
        self.assertIn("possible_publication_under_other_id",value["exceptions"])
        self.assertNotIn("different_time",value["exceptions"])
        shifted = self.run_local(saved(row("A",publishDate="2027-01-08T09:00:01")), *args)
        self.assertIn("different_time", shifted["exceptions"])
        nested = {"posts":[dict(id="A", content="privateCopy", state="QUEUE", publishDate=WHEN+"Z",
                                integration={"id":"privateID", "providerIdentifier":"bluesky"})]}
        mismatch = self.run_local(nested, str(calendar), "--postiz-list", "--as-of", OBSERVED)
        self.assertIn("different_time", mismatch["exceptions"])

    def test_adjacent_failure_even_if_no_provider_text(self):
        calendar = self.cwd / "private.csv"
        calendar.write_text("id,account,provider,at,text\nA,privateID,bluesky,2027-01-08T09:00:00Z,privateCopy\n")
        args = (str(calendar), "--postiz-tool", "--as-of", OBSERVED)
        result = self.run_local(saved(row("A"), row("B", state="ERROR")), *args)
        self.assertEqual(result["other_ids_with_provider_flags"], 1)
        self.assertEqual(result["saved_rows_outside_approval_list"], 1)
        self.assertEqual(result["counts"]["match"], 1)

    def test_independent_calendar_timezone_and_provider_notice_on_recheck(self):
        calendar = self.cwd / "private.csv"
        calendar.write_text("id,account,provider,at,text\nA,privateID,bluesky,2027-01-08T04:00:00-05:00,privateCopy\n")
        args = (str(calendar), "--postiz-tool", "--as-of", OBSERVED)
        same = self.run_local(saved(row("A")), *args, code=0)
        self.assertEqual(same["counts"]["match"], 1)
        flagged = self.run_local(saved(row("A", note="privateWarn")), *args)
        self.assertIn("provider_note", flagged["exceptions"])
        previous = self.cwd / "private.json"
        previous.write_text(json.dumps(saved(row("A",state="PUBLISHED"))))
        recheck = self.run_local(saved(row("A")), *args, "--previous", str(previous),
                                 "--previous-as-of", "2027-01-07T08:59:00Z")
        self.assertEqual(recheck["counts"]["match"], 0)
        self.assertFalse(recheck["replies_checked"])


if __name__ == "__main__":
    unittest.main()
