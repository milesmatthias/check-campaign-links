"""Flat skill and maintained adapter must agree on saved-list and receipt workflows."""

from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
TIME = "2026-12-19T13:00:00Z"
COPY = "Example with a PRIVATE token"
OBSERVED = "2026-12-19T09:00:00Z"


def post(key, content=COPY, at=TIME, account="privateAcct", provider="x", state="QUEUE", **kwargs):
    return dict(id=key, state=state, content=content, publishDate=at, **kwargs,
                integration=dict(id=account, providerIdentifier=provider))


class SavedList(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.approvals = self.directory / "PRIVATE calendar.csv"
        self.approvals.write_text("id,account,provider,at,text,group\n"
                                  f"parent,privateAcct,x,{TIME},{COPY},g\n"
                                  f"reply,privateAcct,x,{TIME},Link,g\n"
                                  f"entry,privateAcct,x,{TIME},Offer,\n")
        self.receipts = self.directory / "PRIVATE receipts.csv"
        self.receipts.write_text("approval_id,post_id\nparent,J1\nreply,J2\nentry,J3\n")
        self.args = [str(self.approvals), "--id-map", str(self.receipts), "--postiz-list",
                     "--as-of", OBSERVED]
        self.rows = [post("J3", "Offer"), post("J1"), post("J2", "Link")]

    def call(self, rows, *args, code=1, raw=None):
        original = {f: f.read_bytes() for f in self.directory.iterdir()}
        if raw is None:
            raw = ("📋 Posts:\r\n" + json.dumps(dict(posts=rows))).encode("utf-8")
        results = []
        programs = ["examples/audit_calendar.py", "skills/audit-postiz-queue/audit_calendar.py"]
        if "--scan" in args:
            programs.append("skills/audit-postiz-queue/scan_queue.py")
        for path in programs:
            p = subprocess.run([sys.executable, "-I", "-B", "-S", str(ROOT / path), *args, "--strict"],
                               cwd=self.directory, input=raw, capture_output=True, timeout=8)
            self.assertEqual(p.returncode, code, (path, p.stdout[:250], p.stderr[:250]))
            self.assertFalse(p.stderr)
            for secret in (b"PRIVATE", b"privateAcct", b"example.org", b"Offer", b"provider-response"):
                self.assertNotIn(secret, p.stdout)
            results.append(json.loads(p.stdout))
        self.assertEqual(results[0], results[1])
        if len(programs) == 3:
            if code == 2:
                self.assertEqual(results[2]["status"], "invalid")
                self.assertFalse(results[2]["retry_authorized"])
            else:
                self.assertEqual(results[0], results[2])
        self.assertFalse(results[0]["retry_authorized"])
        self.assertEqual(original, {f: f.read_bytes() for f in self.directory.iterdir()})
        return results[0]

    def test_identical_text_and_distinct_normalized_time_conflicts(self):
        rows = [post("C", at="2026-12-19T09:30:00-05:00"), post("A"),
                post("B", "Different", "2026-12-19T08:00:00-05:00"),
                post("other", account="privateAcct2"), post("network", provider="threads")]
        result = self.call(rows, "--scan")
        self.assertEqual(result["groups"], {"same_time": [["A", "B"]], "repeated_queued_text": [["A", "C"]]})
        self.assertEqual(result["queued_ids_to_review"], ["A", "B", "C"])
        self.assertEqual(result["queued_ids_compared"], 5)
        self.assertEqual(result["time_basis"], "unknown")
        self.assertFalse(result["approvals_checked"] or result["replies_checked"] or result["delivery_verified"])
        self.assertEqual(result, self.call(list(reversed(rows)), "--scan"))

    def test_close_time_is_opt_in_and_at_threshold_is_excluded(self):
        rows = [post("one"), post("two", "Different", "2026-12-19T13:59:59Z"),
                post("three", "Other", "2026-12-19T14:59:59Z")]
        self.assertEqual(self.call(rows, "--scan", code=0)["groups"], {})
        self.assertEqual(self.call(rows, "--scan", "--within-minutes", "60")["groups"],
                         {"nearby_times": [["one", "two"]]})

    def test_publication_evidence_does_not_approve_a_retry(self):
        rows = [post("A"), post("B", state="PUBLISHED"), post("C", state="DRAFT"),
                post("D", state="ERROR", error="provider-response", releaseURL="https://example.org/private")]
        result = self.call(rows, "--scan")
        self.assertEqual(result["groups"], {"possible_prior_publication": [["A", "B", "D"]]})
        self.assertEqual(result["other_ids_to_review"], ["D"])
        self.assertEqual(result["queued_ids_to_review"], ["A"])
        self.assertEqual(result["exceptions"]["provider_notice"], ["D"])
        self.assertEqual(self.call([post("A", releaseId="PRIVATE")], "--scan")["groups"], {})

    def test_recurrence_and_duplicate_id_are_excluded_not_conflated(self):
        result = self.call([post("one", intervalInDays=7), post("one", actualDate=TIME),
                            post("two"), post("two"), post("three")], "--scan")
        self.assertEqual(result["queued_ids_compared"], 1)
        self.assertEqual(result["groups"], {})
        self.assertEqual(result["excluded_from_comparison"],
                         {"recurring_post": ["one"], "ambiguous_saved_id": ["two"]})
        self.assertEqual(result["other_ids_to_review"], ["one", "two"])

    def test_blank_content_private_flag_and_unknown_time(self):
        result = self.call([post("one", ""), post("two", None, at="bad", note="provider-response")], "--scan")
        self.assertEqual(result["exceptions"]["blank_or_unsupported_copy"], ["one", "two"])
        self.assertEqual(result["exceptions"]["provider_note"], ["two"])
        self.assertEqual(result["exceptions"]["unconfirmed_time"], ["two"])
        self.assertEqual(result["groups"], {})

    def test_no_rows_not_a_clearance(self):
        for rows in ([], [post("one", state="DRAFT")], [post("one", state="PUBLISHED")]):
            self.assertEqual(self.call(rows, "--scan")["status"], "attention")

    def test_scan_counts_and_input_limits(self):
        rows = [post(f"ID_PRIVATE_{i}") for i in range(1500)]
        summary = self.call(rows, "--scan", "--counts-only")
        self.assertEqual(summary["queued_ids_to_review"], len(rows))
        self.assertEqual(summary["groups"], {"same_time": 1, "repeated_queued_text": 1})
        self.assertLess(len(json.dumps(summary)), 1400)
        for raw in (b"untrusted\n{}", b'{"posts": [], "posts":[]}', b" " * (2*1024*1024)+b'{"posts":[]}'):
            self.assertEqual(self.call([], "--scan", raw=raw, code=2)["status"], "invalid")

    def test_stale_and_passed(self):
        self.assertEqual(self.call([post("one")], "--scan", "--as-of", TIME)["exceptions"],
                         {"mistimed_or_overdue": ["one"]})
        utc = datetime.now(timezone.utc)
        stale = (utc - timedelta(days=2)).isoformat()
        self.assertEqual(self.call([post("one")], "--scan", "--as-of", stale,
                                   "--fresh-within", "5")["status"], "unusable_time")

    def test_invalid_combinations(self):
        for flags in (["--scan", "--fresh-within", "5"], ["--scan", "--id-map", str(self.receipts)],
                      ["--scan", "--within-minutes", "0"], ["--scan", "--previous", "PRIVATE"],
                      ["--scan", "--within-minutes", "1441"], ["--scan", str(self.approvals)], []):
            self.assertEqual(self.call([], *flags, code=2)["status"], "invalid")

    def test_mapping_keeps_approval_ids_and_does_not_leak_receipts(self):
        result = self.call(self.rows, *self.args, code=0)
        self.assertEqual(result["id_basis"], "approval_id")
        self.assertEqual(result["ids_by_decision"]["match"], ["parent", "reply", "entry"])
        self.assertEqual(result["mapped_approvals"], 3)
        self.rows[0]["integration"]["id"] = "wrong"
        result = self.call(self.rows, *self.args)
        self.assertEqual(result["exceptions"], {"different_account": ["entry"]})
        self.assertNotIn("J3", json.dumps(result))

    def test_missing_pair_never_guessed_even_when_same_id_and_text(self):
        self.receipts.write_text("approval_id,post_id\nentry,J3\nparent,J1\n")
        self.rows[-1]["id"] = "reply"
        result = self.call(self.rows, *self.args)
        self.assertEqual(result["ids_by_decision"], {"hold": ["parent"], "review": ["reply"], "match": ["entry"]})
        self.assertEqual(result["exceptions"]["missing_scheduling_receipt"], ["reply"])
        self.assertEqual(result["saved_rows_outside_approval_list"], 1)
        self.receipts.write_text("approval_id,post_id\n")
        self.assertEqual(self.call(self.rows, *self.args)["mapped_approvals"], 0)

    def test_missing_saved_row_differs_from_missing_receipt(self):
        result = self.call(self.rows[:2], *self.args)
        self.assertEqual(result["exceptions"], {"missing_saved_id": ["reply"], "dependent_row_needs_review": ["parent"]})
        self.rows[-1]["content"] = ""
        result = self.call(self.rows, *self.args)
        self.assertNotIn("missing_saved_id", result["exceptions"])
        self.assertIn("reply", result["ids_by_decision"]["review"] + result["ids_by_decision"]["hold"])

    def test_rejects_unknown_or_ambiguous_receipts(self):
        for mapping in ("parent,J1\nparent,J1\n", "parent,J1\nreply,J1\n", "extra,J1\n",
                        "parent,J1\nparent,J2\n", "parent,\n", "a,b,PRIVATE\n"):
            self.receipts.write_text("approval_id,post_id\n"+mapping)
            self.assertEqual(self.call(self.rows, *self.args, code=2)["status"], "invalid")

    def test_minimal_export_preserves_publication_for_approval_and_direct_ids(self):
        prior = self.directory / "old.json"
        prior.write_text(json.dumps({"posts": [dict(self.rows[0], state="PUBLISHED"), *self.rows[1:]]}))
        raw = json.dumps({"posts": self.rows}).encode()
        flags = ["--as-of", OBSERVED, "--previous", str(prior), "--previous-as-of", "2026-12-19T08:00:00Z"]
        result = self.call([], *self.args[:3], *flags, raw=raw)
        self.assertEqual(result["exceptions"], {"prior_publication_evidence": ["entry"]})
        self.assertEqual(result["recheck"]["changes"]["still_flagged"], ["entry"])
        self.approvals.write_text(self.approvals.read_text().replace("entry,", "J3,").replace(
            "parent,", "J1,").replace("reply,", "J2,"))
        direct = self.call([], str(self.approvals), *flags, raw=raw)
        self.assertEqual(direct["exceptions"], {"prior_publication_evidence": ["J3"]})

    def test_unassigned_publication_without_receipt_does_not_resolve_id(self):
        self.receipts.write_text("approval_id,post_id\nparent,J1\nreply,J2\n")
        rows = [dict(self.rows[0], id="parent", state="PUBLISHED"), *self.rows[1:]]
        for key in ("parent", "entry", "outside"):
            rows[0]["id"] = key
            result = self.call(rows, *self.args)
            self.assertEqual(result["exceptions"], {"missing_scheduling_receipt": ["entry"],
                             "possible_publication_under_other_id": ["entry"]})
            self.assertEqual(result["ids_by_decision"]["review"], ["entry"])
            self.assertEqual(result["saved_rows_outside_approval_list"], 1)
        prior = self.directory / "before.json"
        prior.write_text(json.dumps({"posts": rows}))
        result = self.call(rows[1:], *self.args, "--previous", str(prior),
                           "--previous-as-of", "2026-12-19T08:00:00Z")
        self.assertIn("possible_publication_under_other_id", result["exceptions"])

    def test_emoji_sequences_are_compared_exactly_and_never_normalized(self):
        message = "👩‍💻 Standup"
        other = "👩💻 Standup"
        rows = [post("A",message), post("B",message,"2026-12-20T09:00:00Z"),
                post("C",other,"2026-12-20T15:00:00Z"), post("D",message,state="PUBLISHED")]
        result = self.call(rows,"--scan")
        self.assertEqual(result["groups"], {"repeated_queued_text":[["A","B"]],
                                             "possible_prior_publication":[["A","B","D"]]})
        self.assertNotIn("blank_or_unsupported_copy",result["exceptions"])
        self.assertEqual(self.call([post("x","\u200d")],"--scan")["exceptions"],
                         {"blank_or_unsupported_copy":["x"], "unsupported_copy":["x"]})

    def test_provider_shape_from_list_query_and_cli(self):
        # Fixed, fictional version of the selected fields in gitroomhq/postiz-app
        # ed3eeb6 posts.repository.ts and the posts:list wrapper at 1a6b7c2.
        rows = [{"id":"q1", "content":"One", "publishDate":"2026-12-20T17:45:00.000Z",
                 "releaseURL":None, "releaseId":None, "state":"QUEUE", "error":None,
                 "note":None, "intervalInDays":None, "group":"g1", "creationMethod":"API",
                 "settings":'{"__type":"bluesky"}', "tags":[{"tag":{"id":"fall","name":"PRIVATE"}}],
                 "integration":{"id":"channel","providerIdentifier":"bluesky",
                                "picture":"https://example.org/p", "name":"PRIVATE"}}]
        rows.extend([dict(rows[0],id="q2",group="g2"),
                     dict(rows[0],id="q3",group="g3",intervalInDays=2,actualDate=TIME)])
        raw=json.dumps(dict(posts=rows),indent=2).encode()
        result=self.call([], "--scan",raw=raw)
        self.assertEqual(self.call(rows,"--scan"),result)
        self.assertEqual(result["groups"],{"repeated_queued_text":[["q1","q2"]],"same_time":[["q1","q2"]]})
        self.assertEqual(result["excluded_from_comparison"],{"recurring_post":["q3"]})

    def test_prior_receipt_evidence_survives_disappearance(self):
        prior = self.directory / "PRIVATE.json"
        prior.write_text(json.dumps({"posts": [*self.rows, post("pending", "Offer", state="PUBLISHED")]}))
        result = self.call(self.rows, *self.args, "--previous", str(prior),
                           "--previous-as-of", "2026-12-19T08:00:00Z")
        self.assertEqual(result["exceptions"]["possible_publication_under_other_id"], ["entry"])
        self.assertEqual(result["recheck"]["changes"]["still_flagged"], ["entry"])
        self.rows[0]["error"] = "provider-response"
        result = self.call(self.rows, *self.args, "--counts-only")
        self.assertNotIn("entry", json.dumps(result))
        self.assertEqual(result["exceptions"]["provider_error"], 1)


if __name__ == "__main__":
    unittest.main()
