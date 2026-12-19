"""Explicit version selection for a saved, native postsListTool result. All data is fictional."""

from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/check-campaign-links/scripts"))
from offline_mcp import execute
from queue_scan import POSTIZ_VERSIONS, scan_tool, tool_posts

NOW = datetime(2027, 1, 8, 11, tzinfo=timezone.utc)
EARLIEST = ("2.24.0", "2.25.0")
INTERMEDIATE = ("2.25.1", "2.25.2", "2.25.3", "2.26.0", "2.26.1", "2.26.2", "2.26.3", "2.26.4")
CURRENT = ("2.27.0", "2.28.0", "2.30.0")


def post(key="q1", **changes):
    return {"id": key, "integrationId": "profile-private", "platform": "bluesky",
            "content": "private approved copy", "state": "QUEUE", "publishDate": "2027-01-08T12:00:00",
            "integrationName": "private channel", "settings": {"other": "private"},
            "group": "private-group", **changes}


def saved(*rows):
    return {"output": {"posts": list(rows)}}


def mcp(data, version):
    return execute("scan_postiz_queue", {**data, "postiz_version": version}, None)["structuredContent"]


class VersionedScan(unittest.TestCase):
    def test_pinned_shapes_include_null_or_omit_whole_keys(self):
        self.assertEqual(POSTIZ_VERSIONS, EARLIEST + INTERMEDIATE + CURRENT)
        for version in POSTIZ_VERSIONS:
            with self.subTest(version=version):
                signals = {} if version in EARLIEST else {"error": None}
                if version in CURRENT:
                    signals.update(note=None, integrationPicture=None)
                data = saved(post(**signals))
                result = scan_tool(data, False, None, NOW, version)
                self.assertEqual(mcp(data, version), result)
                self.assertEqual(result["postiz_version"], version)
                self.assertEqual(result["version_source"], "caller_declared")
                self.assertFalse(result["delivery_verified"] or result["retry_authorized"])
                self.assertNotIn("private", str(result))
                source = tool_posts(data, version)["posts"][0]
                for field in ("error", "note"):
                    self.assertEqual(field in source, field in signals)
                if version in CURRENT:
                    self.assertNotIn("unavailable_fields", result)
                    self.assertEqual(result["status"], "checked")
                    self.assertEqual({k:v for k,v in result.items() if k not in ("postiz_version", "version_source")},
                                     scan_tool(data, False, None, NOW))
                else:
                    self.assertEqual(result["status"], "attention")
                    absent = ["note", "integrationPicture"]
                    self.assertEqual(result["unavailable_fields"], (["error"] if version in EARLIEST else []) + absent)
                    self.assertIn("warnings may be missing", result["scope_note"])
                    with self.assertRaises(ValueError):
                        scan_tool(data, False, None, NOW)

    def test_crossed_versions_and_partial_rows_fail_even_when_counts_only(self):
        for version, data in [
                ("2.24.0", saved(post(error=None))),
                ("2.25.1", saved(post())),
                ("2.26.2", saved(post(error=None, note=None))),
                ("2.26.2", saved(post(error=None, integrationPicture=None))),
                ("2.26.4", saved(post(error=None), post("q2"))),
                ("2.26.4", saved(post(error=[]))),
                ("2.27.0", saved(post(error=None))),
                ("2.30.0", saved(post(note=None))),
                ("2.25.0", saved(post(publishDate="2027-01-08T12:00:00Z"))),
                ("2.26.2", {"output": {"posts": [], "other": True}})]:
            with self.subTest(version=version, fields=list(data["output"])):
                with self.assertRaises(ValueError):
                    scan_tool(data, True, None, NOW, version)
                self.assertEqual(mcp(data, version)["status"], "invalid")
        for value in ("2.23.0", "2.29.0", "2.31.0", "2.26", "2.26.2-custom", "", False, {}, [], None):
            self.assertEqual(mcp(saved(), value)["status"], "invalid")
        with self.assertRaises(ValueError):
            scan_tool({**saved(post(error=None)), "postiz_version": "2.26.2"}, False, None, NOW)

    def test_provider_errors_repeats_and_uncertain_delivery_survive(self):
        data = saved(post(error=None), post("q2", publishDate="2027-01-08T15:00:00", error=None),
                     post("f3", state="ERROR", error="private failure"),
                     post("p4", state="PUBLISHED", error=None))
        result = mcp(data, "2.26.2")
        self.assertEqual(result["groups"]["repeated_queued_text"], [["q1", "q2"]])
        self.assertEqual(result["exceptions"]["provider_error"], ["f3"])
        self.assertEqual(result["exceptions"]["check_delivery_state"], ["f3"])
        self.assertNotIn("private", str(result))
        summary = mcp({**data, "counts_only": True}, "2.26.2")
        self.assertEqual(summary["groups"]["repeated_queued_text"], 1)
        self.assertEqual(summary["exceptions"]["provider_error"], 1)
        for key in ("q1","q2","p4","f3","private"):
            self.assertNotIn(key, str(summary))
        self.assertIn("error_state", mcp(saved(post(state="ERROR")), "2.24.0")["exceptions"])
        stale = scan_tool({**data,"as_of":"2027-01-08T10:00:00Z"}, False, 5, NOW, "2.26.2")
        self.assertEqual(stale["status"], "unusable_time")
        self.assertNotIn("groups", stale)

    def test_version_does_not_authorize_a_send_or_mask_missing_evidence(self):
        data = saved(post(error=None))
        request = {"type": "schedule", "date": "2027-01-08T12:00:00Z",
                   "posts": [{"integration": {"id": "profile-private"},
                              "value": [{"content": "private approved copy"}]}]}
        candidate = {"integrationId": "profile-private", "platform": "bluesky",
                     "publishDate": "2027-01-09T11:30:00Z", "content": "different"}
        for extra in ({"attempt": request}, {"candidate": candidate}):
            answer = mcp({**data, **extra}, "2.26.2")
            self.assertEqual(answer["status"], "attention")
            self.assertFalse(answer["retry_authorized"] or answer["delivery_verified"] or answer["range_verified"])
            self.assertNotIn("private", str(answer))
            self.assertIn("note", answer["unavailable_fields"])
        response = mcp({**data, "attempt": request}, "2.26.2")
        self.assertEqual(response["decision"], "hold_retry")
        self.assertFalse(response["attempt_confirmed"])

    def test_versioned_cli_and_both_standalone_checks_match_mcp(self):
        data = saved(post(error=None))
        flag = ["--postiz-version","2.26.2","--strict"]
        with TemporaryDirectory() as tmp:
            def run(argv, expected, payload=data):
                result = subprocess.run([sys.executable, "-I", "-S", "-B", ROOT/argv[0], *argv[1:]],
                                        input=json.dumps(payload).encode(), capture_output=True, cwd=tmp, timeout=10)
                self.assertEqual(result.returncode, expected, result.stdout[:100])
                self.assertFalse(result.stderr)
                self.assertNotIn(b"private", result.stdout)
                self.assertFalse(list(Path(tmp).iterdir()))
                return json.loads(result.stdout)
            target = mcp(data, "2.26.2")
            self.assertEqual(run(["campaign.py","scan",*flag], 1), target)
            run(["campaign.py","queue",*flag], 2)
            current = saved(post(error=None, note=None))
            run(["campaign.py","scan",*flag,"--postiz-version=2.30.0"], 2, current)
            run(["campaign.py","scan",*flag,"--postiz-version","2.26.2"], 2)
            run(["campaign.py","scan",*flag], 2, saved(post(error=None,note=None)))
            for file in ("examples/audit_calendar.py", "skills/audit-postiz-queue/audit_calendar.py",
                         "skills/audit-postiz-queue/scan_queue.py"):
                self.assertEqual(run([file,"--scan","--postiz-tool",*flag], 1), target)
                self.assertEqual(run([file,"--scan","--postiz-tool",*flag], 1, data["output"]), target)
                run([file,"--scan","--postiz-list",*flag], 2, {"posts":[]})
                run([file,"--scan","--postiz-tool",*flag,"--postiz-version=2.30.0"], 2, current)
                run([file,"--scan","--postiz-tool",*flag,"--postiz-version","2.26.2"], 2)
                run([file,"--scan","--postiz-tool","--strict"], 2)
            run(["examples/audit_calendar.py","--postiz-tool",*flag,"fake.csv","--as-of","2027-01-01T00:00:00Z"], 2)


if __name__ == "__main__":
    unittest.main()
