"""Offline scheduling requests with missing responses. All records are fictional."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/check-campaign-links/scripts"))
from offline_mcp import execute
from queue_scan import scan_tool

AT = "2027-01-14T20:00:00"
NOW = datetime(2027, 1, 14, 20, 20, tzinfo=timezone.utc)
COPY = "Roasting guide https://example.org/private-parameter"
PROFILE = "coffee-private"
ANOTHER = "weekly-private"


def target(profile=PROFILE, text=COPY, **extras):
    return {"integration": {"id": profile}, "value": [{"content": text}], **extras}


def request(*targets, **extras):
    return {"type": "schedule", "date": "2027-01-14T12:00:00-08:00",
            "posts": list(targets) or [target()], **extras}


def row(id="ID1", profile=PROFILE, **extras):
    return dict({"id": id, "integrationId": profile, "platform": "tiktok", "publishDate": AT,
                 "state": "QUEUE", "content": COPY, "error": None, "note": None}, **extras)


def data(*rows, **extras):
    return {"output": {"posts": list(rows)}, "attempt": request(), **extras}


def full(r, **extras):
    v = r.copy()
    v["integration"] = {"id": v.pop("integrationId"), "providerIdentifier": v.pop("platform")}
    v["publishDate"] += "Z"
    return {**v, **extras}


def command(path, args, stdin, work):
    raw = stdin if type(stdin) is bytes else json.dumps(stdin).encode()
    result = subprocess.run([sys.executable, "-IBS", ROOT / path, *args], input=raw, cwd=work,
                            capture_output=True, timeout=10)
    assert not result.stderr
    return result.returncode, json.loads(result.stdout)


class Attempt(unittest.TestCase):
    def check(self, payload, counts=False, age=None):
        r = scan_tool(payload, counts, age, NOW)
        self.assertEqual(r["decision"], "hold_retry")
        self.assertEqual(r["check"], "postiz_attempt")
        self.assertFalse(r["retry_authorized"] or r["attempt_confirmed"] or r["delivery_verified"])
        if r["status"] == "attention":
            self.assertFalse(r["approvals_checked"] or r["media_checked"] or r["replies_checked"] or r["range_verified"])
        for literal in [COPY, "example.org", "private-", PROFILE, ANOTHER, "privateSettings", "privateNote"]:
            self.assertNotIn(literal, json.dumps(r))
        return r

    def test_each_target_stays_separate_in_request_order(self):
        values = [target(), target(ANOTHER), target("third"), target("fourth"), target("fifth")]
        p = data(row("noise", "other"), row("C", "third", state="ERROR", error="privateError"),
                 row("D2", "fourth", publishDate="2027-01-14T19:58:00"),
                 row("B", ANOTHER, state="PUBLISHED"), row("A"),
                 row("D1", "fourth", content="ROASTING   guide https://example.org/changed"),
                 row("noise2", "fifth", publishDate="2027-01-14T19:58:00", content="Other words"),
                 attempt=request(*values, tags=[], shortLink=False, creationMethod="CLI"))
        r = self.check(p)
        self.assertEqual(r["totals"], {"one_possible_record": 3, "multiple_possible_records": 1,
                                        "no_candidate_in_list": 1})
        self.assertEqual([t["post_number"] for t in r["targets"]], [1, 2, 3, 4, 5])
        self.assertEqual([[x["id"] for x in t["records"]] for t in r["targets"]],
                         [["A"], ["B"], ["C"], ["D2", "D1"], []])
        self.assertEqual(r["targets"][3]["records"][1]["text"], "same_wording")
        self.assertEqual(r["targets"][2]["signals"]["error_state"], 1)

    def test_empty_list_and_absent_profile_do_not_authorize_resend(self):
        for p in [data(), data(row("A", ANOTHER))]:
            t = self.check(p)["targets"][0]
            self.assertEqual(t["finding"], "no_candidate_in_list")
            self.assertIn("profile_absent", t["limits"])

    def test_same_time_or_copy_and_unknown_wording(self):
        t = self.check(data(row("A", content="A different post"), row("B", content="",
                            publishDate="2027-01-10T11:00:00"), row("C", state="DRAFT",
                            publishDate="2027-01-07T10:00:00")))["targets"][0]
        self.assertEqual((t["possible_rows"], t["unresolved_rows"]), (2, 1))
        self.assertEqual([(r["time"], r["text"]) for r in t["records"]],
                         [("same_second", "different"), ("different", "unknown"), ("different", "exact")])

    def test_second_precision(self):
        for at, slot in [("2027-01-14T20:00:00.999999Z", "same_second"),
                         ("2027-01-14T20:00:01Z", "different"),
                         ("2027-01-14T19:59:59.999999Z", "different")]:
            t = self.check(data(row(), attempt=request(date=at)))["targets"][0]
            self.assertEqual(t["records"][0]["time"], slot)

    def test_ignore_private_metadata_and_do_not_match_a_child(self):
        posts = [target(settings={"label": "privateSettings"}, value=[
            {"content": "The parent", "image": [{"path": "private-image"}], "delay": 0},
            {"content": COPY}])]
        t = self.check(data(row(publishDate="2027-01-15T20:00:00"), attempt=request(*posts)))["targets"][0]
        self.assertEqual(t["possible_rows"], 0)
        self.assertIn("replies_omitted", t["limits"])

    def test_preserve_ambiguity_and_provider_signals(self):
        t = self.check(data(row(state="ERROR", note="privateNote"),
                            row(platform="bluesky", error="privateError")))["targets"][0]
        self.assertEqual(t["signals"]["ambiguous_saved_id"], 2)
        self.assertEqual(t["signals"]["provider_note"], 1)
        self.assertEqual(t["signals"]["provider_error"], 1)
        self.assertIn("conflicting_providers", t["limits"])

    def test_no_ids_in_counts_only_and_bound_results(self):
        p = data(*(row("Saved"+str(i)) for i in range(280)))
        t = self.check(p)["targets"][0]
        self.assertEqual(t["omitted_rows"], 30)
        self.assertEqual(t["possible_rows"], 280)
        self.assertEqual(len(t["records"]), 250)
        summary = self.check(p, True)
        self.assertNotIn("Saved", json.dumps(summary))
        self.assertEqual(summary["targets"][0]["signals"], t["signals"])

    def from_list(self, *posts, counts=False):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "request.json"
            f.write_text(json.dumps(request()))
            args = ["--scan", "--strict", "--attempt", f]
            if counts:
                args.append("--counts-only")
            code, result = command("skills/audit-postiz-queue/audit_calendar.py", args, {"posts": list(posts)}, tmp)
            self.assertEqual(code, 1)
            return result["targets"][0]

    def test_duplicate_id_cannot_hide_a_conflicting_release_reference(self):
        t = self.from_list(full(row()), full(row(state="PUBLISHED", content="Updated",
                           publishDate="2027-01-14T21:00:00"), releaseId="private-reference"))
        self.assertEqual((t["possible_rows"], t["unresolved_rows"]), (1, 1))
        self.assertEqual(t["signals"]["publication_reference"], 1)
        self.assertEqual(t["signals"]["ambiguous_saved_id"], 2)
        self.assertFalse(t["records"][1]["possible"])

    def test_recurring_record_retained_for_review_without_inferring_match(self):
        t = self.from_list(full(row(content="Updated", publishDate="2027-01-07T20:00:00"),
                                intervalInDays=7, actualDate=AT+"Z"))
        self.assertEqual((t["possible_rows"], t["unresolved_rows"]), (0, 1))
        self.assertIn("recurrence_needs_review", t["records"][0]["flags"])

    def test_private_summary_includes_unknown_time_and_wording(self):
        t = self.from_list(full(row(), publishDate="invalid"), full(row("B", content="")), counts=True)
        self.assertEqual(t["signals"]["time_unknown"], 1)
        self.assertEqual(t["signals"]["text_unknown"], 1)
        self.assertNotIn("records", t)

    def test_prioritize_possible_rows_across_profiles_before_uncertainties(self):
        p = data(*(row("N"+str(j), content="", publishDate="2027-01-12T18:00:00") for j in range(250)),
                 row("K", ANOTHER), attempt=request(target(), target(ANOTHER)))
        first, second = self.check(p)["targets"]
        self.assertEqual(second["records"][0]["id"], "K")
        self.assertEqual(first["omitted_rows"], 1)
        # Even an earlier profile filled with plausible matches cannot hide this one.
        for item in p["output"]["posts"]:
            item["content"] = COPY
        first, second = self.check(p)["targets"]
        self.assertEqual(second["records"][0]["id"], "K")
        self.assertEqual(first["omitted_rows"], 1)

    def test_freshness_gate(self):
        old = self.check(data(row(), as_of=AT+"Z"), age=10)
        self.assertEqual(old["status"], "unusable_time")
        self.assertNotIn("targets", old)
        new = self.check(data(row(), as_of=AT+"Z"), age=21)
        self.assertEqual(new["time_basis"], "clock_checked")

    def test_invalid_attempts_do_not_fall_back_to_queue_scan(self):
        for a in [request(type="draft"), request(type="now"), None, {}, request(date=AT),
                  request(target(), target()), request(posts=[]), request(target(value=[])),
                  request(target(text=None)), request(target(unknown=True)), request(target(profile="")),
                  request(target(value=[{"content": COPY, "delay": True}])), request(api_key="private-credential"),
                  request(target(value=[{"content": COPY, "image": "private-media"}])),
                  request(*(target("a"+str(i)) for i in range(101)))]:
            with self.assertRaises(ValueError):
                scan_tool(data(row(), attempt=a), False, None, NOW)
        for extras in [{"candidate": {}}, {"repeat_days": 2}, {"within_minutes": 5}]:
            with self.assertRaises(ValueError):
                scan_tool(data(row(), **extras), False, None, NOW)

    def test_tool_adapters_agree_and_fail_closed(self):
        p = data(row(), row("A", ANOTHER))
        want = self.check(p)
        mcp = execute("scan_postiz_queue", p, None)
        self.assertEqual(mcp["structuredContent"], want)
        self.assertFalse(mcp["isError"])
        self.assertTrue(execute("scan_postiz_queue", data(attempt={}), None)["isError"])
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "attempt.json"
            f.write_text(json.dumps(p["attempt"]))
            for path in ["skills/audit-postiz-queue/audit_calendar.py", "examples/audit_calendar.py"]:
                args = ["--strict", "--scan", "--postiz-tool", "--attempt", f]
                self.assertEqual(command(path, args, p["output"], tmp), (1, want))
            self.assertEqual(command("campaign.py", ["scan", "--strict"], p, tmp), (1, want))

    def test_cli_heading_release_and_recurrence(self):
        item = full(row("M", state="ERROR"), error="private-error", releaseId="private-reference",
                    intervalInDays=3, actualDate=AT+"Z")
        raw = ("📋 Posts:\r\n" + json.dumps({"posts": [item]})).encode()
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "request.json"
            f.write_text(json.dumps(request()))
            code, r = command("skills/audit-postiz-queue/audit_calendar.py",
                              ["--scan", "--strict", "--attempt", f], raw, tmp)
        self.assertEqual(code, 1)
        v = r["targets"][0]["records"][0]
        self.assertEqual(v["time"], "same")
        self.assertEqual(v["flags"], ["error_state", "provider_error", "publication_reference", "recurrence_needs_review"])
        self.assertNotIn("private-", json.dumps(r))

    def test_invalid_request_and_mode_combinations(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "request.json"
            f.write_text('{"type":"schedule","type":"schedule","date":"2027-01-14T00:00:00Z","posts":[]}')
            for args in [[], ["--scan"], ["--scan", "--candidate", f], ["--scan", "--repeat-days", "1"]]:
                code, report = command("skills/audit-postiz-queue/audit_calendar.py",
                                      ["--attempt", f, *args], {"posts": []}, tmp)
                self.assertEqual(code, 2)
                self.assertFalse(report["retry_authorized"])


if __name__ == "__main__":
    unittest.main()
