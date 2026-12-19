"""Bluesky checks are entirely offline. Fixtures contain fictional DIDs, CIDs and post text."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TREE = Path(__file__).resolve().parents[1]
SKILL = TREE / "skills" / "verify-bluesky-thread"
PROGRAM = SKILL / "verify_thread.py"
FIXTURE = TREE / "examples" / "bluesky-thread.json"
sys.path.insert(0, str(SKILL))
import verify_thread as verify

CLOCK = datetime(2026, 12, 4, 18, 35, tzinfo=timezone.utc)


def clean():
    example = json.loads(FIXTURE.read_text(encoding="utf-8"))
    points = example["response"]["posts"]
    points[3]["record"]["reply"]["parent"] = deepcopy(example["receipts"][1])
    points[0]["record"]["facets"][0]["features"][0]["uri"] = example["plan"]["parts"][3]["links"][0]
    return example


class Threads(unittest.TestCase):
    def setUp(self):
        self.data = clean()
        self.log = self.data["receipts"]
        self.posts = self.data["response"]["posts"]
        self.parts = self.data["plan"]["parts"]

    def report(self, **kwargs):
        result = verify.evaluate(self.data, now=CLOCK, **kwargs)
        self.assertIs(result["retry_authorized"], False)
        for value in ("did:plc:", "at://", "bafyre", "example.org", "Route notes"):
            self.assertNotIn(value, json.dumps(result))
        return result

    def issue(self, key, positions):
        report = self.report()
        self.assertEqual(report["status"], "attention")
        self.assertEqual(report["by_reason"][key], positions)
        return report

    def test_demo(self):
        self.data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        result = self.issue("different_parent", [3])
        self.assertEqual(result["by_reason"]["different_links"], [4])
        self.assertEqual(result["reference_conflicts"], [
            {"position": 3, "relation": "parent", "expected_position": 2, "actual_position": 1}])
        self.assertEqual(result["positions_to_review"], 2)
        compact = self.report(counts_only=True)
        self.assertNotIn("reference_conflicts", compact)
        self.assertEqual(compact["by_reason"], {"different_links": 1, "different_parent": 1})

    def test_unordered_readback(self):
        self.posts.reverse()
        self.assertEqual(self.report()["status"], "checked")
        self.assertEqual(self.report()["parts_with_matching_link_targets"], 1)

    def test_no_receipts(self):
        self.log.clear()
        self.posts.clear()
        self.assertTrue(self.issue("missing_receipt", [1, 2, 3, 4])["receipt_count_changed"])

    def test_gap_preserves_positions(self):
        self.log[1] = None
        del self.posts[1]
        self.issue("missing_receipt", [2])
        self.issue("parent_unconfirmed", [3])

    def test_more_slots_than_parts(self):
        self.log.append(None)
        info = self.issue("slot_past_plan", [5])
        self.assertTrue(info["receipt_count_changed"])
        self.assertEqual(info["positions_to_review"], 1)

    def test_sender_reused_id(self):
        self.log[2] = deepcopy(self.log[1])
        del self.posts[-1]
        self.issue("receipt_reused", [2, 3])
        self.issue("parent_unconfirmed", [3, 4])

    def test_duplicate_returned_records(self):
        self.posts.append(deepcopy(self.posts[2]))
        self.issue("record_ambiguous", [1])
        self.issue("root_unconfirmed", [2, 3, 4])

    def test_archived_draft_does_not_prove_delivery(self):
        self.data["receipts"] = [
            {"action": "reply" if i else "post", "result": row, "richText": self.parts[i]["text"]}
            for i, row in enumerate(self.log)]
        self.assertEqual(self.report()["status"], "checked")
        self.data["receipts"][1]["richText"] = "-"
        del self.posts[1]
        self.issue("different_logged_text", [2])
        self.issue("possible_logged_separator", [2])
        self.issue("record_not_returned", [2])

    def test_scheduler_uri_without_cid(self):
        self.data["receipts"] = [{"status": "completed", "postId": row["uri"]} for row in self.log]
        self.assertEqual(self.report()["receipts_with_cid"], 0)
        self.assertEqual(self.report()["status"], "checked")
        self.data["receipts"][0]["status"] = "error"
        self.issue("check_sender_status", [1])
        self.posts[0]["record"]["reply"]["parent"]["cid"] = self.log[0]["cid"]
        self.issue("parent_version_changed", [4])

    def test_failures_in_sender_records(self):
        for which in ("sender", "result", "scheduler"):
            for problem in ({"status": "error"}, {"status": "pending"}, {"error": {}},
                            {"error": []}, {"validationStatus": "unknown"}, {"success": False}):
                with self.subTest(which=which, problem=problem):
                    self.log[1] = deepcopy(clean()["receipts"][1])
                    if which == "scheduler":
                        self.log[1] = {"postId": self.log[1]["uri"], **problem}
                    else:
                        self.log[1] = {"action": "reply", "result": self.log[1]}
                        current = self.log[1] if which == "sender" else self.log[1]["result"]
                        current.update(problem)
                    self.issue("check_sender_status", [2])

    def test_positive_status_and_nullable_error(self):
        self.log[1] = {"action": "reply", "result": dict(self.log[1], status="completed", error=None),
                       "status": "success", "success": True}
        self.assertEqual(self.report()["status"], "checked")
        self.log[1]["result"]["error"] = "provider error"
        self.issue("check_sender_status", [2])

    def test_no_end_of_day_normalization(self):
        bad = "2026-12-03T24:00:00.5Z"
        for field in ("from", "until", "observed_at"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                item = clean()
                target = item if field == "observed_at" else item["plan"]
                target[field] = bad
                verify.evaluate(item, now=CLOCK)
        self.posts[1]["record"]["createdAt"] = bad
        self.posts[1]["indexedAt"] = bad
        self.issue("check_creation_time", [2])
        self.issue("check_index_time", [2])

    def test_flag_sequences_and_unattached_invisible_tags(self):
        flag = "\U0001f3f4\U000e0067\U000e0062\U000e0065\U000e006e\U000e0067\U000e007f"
        self.posts[1]["record"]["text"] = self.parts[1]["text"] = "Final " + flag
        self.assertEqual(self.report()["status"], "checked")
        self.posts[1]["record"]["text"] = self.parts[1]["text"] = "Final " + flag[1:]
        with self.assertRaises(ValueError):
            self.report()

    def test_version_changed_with_same_uri(self):
        self.posts[1]["cid"] = self.log[0]["cid"]
        self.issue("record_version_changed", [2])
        self.issue("parent_version_changed", [3])

    def test_missing_cid(self):
        self.posts[3].pop("cid")
        self.issue("missing_record_version", [3])

    def test_missing_author(self):
        self.posts[0]["author"] = {}
        self.issue("author_unconfirmed", [4])

    def test_unrelated_sender(self):
        self.data["plan"]["account"] = "did:plc:" + "b" * 24
        self.issue("other_account", [1, 2, 3, 4])
        self.issue("author_unconfirmed", [1, 2, 3, 4])

    def test_missing_or_wrong_reply(self):
        self.posts[2]["record"]["reply"] = self.posts[0]["record"].pop("reply")
        self.posts[3]["record"]["reply"]["root"] = self.log[1]
        self.issue("opening_is_reply", [1])
        self.issue("no_reply_reference", [4])
        self.issue("different_root", [3])

    def test_wrong_root_version(self):
        self.posts[3]["record"]["reply"]["root"]["cid"] = self.log[2]["cid"]
        self.issue("root_version_changed", [3])
        self.posts[1]["record"]["reply"]["parent"].pop("uri")
        self.issue("parent_reference_invalid", [2])

    def test_text_change(self):
        self.posts[1]["record"]["text"] += "\n"
        self.issue("different_text", [2])
        self.posts[1]["record"]["text"] = "—"
        self.issue("possible_separator", [2])

    def test_utf8_byte_offsets_and_boundaries(self):
        target = self.posts[0]["record"]["facets"][0]["index"]
        for a, b in [(1, 3), (True, 13), (5, 5), (5, 20), (-1, 8), (4, 5), (5, "19")]:
            with self.subTest(a=a, b=b):
                target.update(byteStart=a, byteEnd=b)
                self.issue("unusable_facets", [4])

    def test_collisions_and_ambiguous_facets(self):
        items = self.posts[0]["record"]["facets"]
        items.append(deepcopy(items[0]))
        self.issue("unusable_facets", [4])
        items.pop()
        items[0]["features"].append(deepcopy(items[0]["features"][0]))
        self.issue("unusable_facets", [4])

    def test_compare_multiple_destinations_in_text_order(self):
        # Two linked spans on the last part. The emoji occupies four bytes.
        links = self.posts[0]["record"]["facets"]
        links[0]["index"]["byteStart"] = 10
        first = deepcopy(links[0])
        first["index"] = {"byteStart": 5, "byteEnd": 9}
        first["features"][0]["uri"] = "https://example.org/info"
        links.append(first)
        self.parts[-1]["links"].insert(0, "https://example.org/info")
        self.assertEqual(self.report()["status"], "checked")
        self.parts[-1]["links"].reverse()
        self.issue("different_links", [4])

    def test_no_link_and_hidden_text(self):
        self.posts[0]["record"].pop("facets")
        self.issue("different_links", [4])
        self.posts[3]["record"]["text"] += "\u200b"
        self.issue("unusable_record", [3])

    def test_capture_and_window_offsets(self):
        self.data["observed_at"] = "2026-12-04T11:11:30-07:00"
        info = self.report()
        self.assertEqual(info["status"], "checked")
        self.assertTrue(info["snapshot_before_window_end"])
        self.data["observed_at"] = "2026-12-04T18:10:01Z"
        self.issue("check_creation_time", [3, 4])
        self.posts[1]["record"]["createdAt"] = "2026-12-04T18:10:00"
        self.issue("check_creation_time", [2, 3, 4])

    def test_age(self):
        self.assertEqual(self.report(fresh_within=4)["status"], "checked")
        self.assertEqual(self.report(fresh_within=3)["status"], "unusable_time")
        self.data["observed_at"] = (CLOCK + timedelta(seconds=1)).isoformat()
        self.assertEqual(self.report()["status"], "unusable_time")

    def test_unexpected_records_and_missing_input(self):
        extra = deepcopy(self.posts[0])
        extra["uri"] = extra["uri"][:-1] + "b"
        self.posts.append(extra)
        with self.assertRaises(ValueError):
            self.report()
        self.posts.pop()
        self.log[1] = {"postId": "internal_id"}
        with self.assertRaises(ValueError):
            self.report()
        self.log[1] = {"result": {}, "action": "repost"}
        with self.assertRaises(ValueError):
            self.report()

    def test_bad_plan(self):
        for field, bad in (("from", "2026-12-04T18:00:00-00:00"),
                           ("from", "2026-12-04T18:00:00+00:93"),
                           ("until", "2026-12-04T15:00:00Z"),
                           ("parts", self.parts * 7), ("parts", self.parts[:1]),
                           ("account", "example.org")):
            with self.subTest(field=field):
                self.data = clean()
                self.data["plan"][field] = bad
                with self.assertRaises(ValueError):
                    self.report()
        for url in ["file:///etc/passwd", "data:text/html,example", "https://a:b@example.org",
                    "https://example.org:65536/", "https://example.org/%F", "http://example.org/a b"]:
            with self.subTest(url=url):
                self.data = clean()
                self.data["plan"]["parts"][0]["links"] = [url]
                with self.assertRaises(ValueError):
                    self.report()

    def test_strict_shapes(self):
        for src in [b'{"receipts":[],"receipts":[]}', b'NaN', b'{"id":Infinity}',
                    b' ' * (verify.MAX_BYTES + 1), b'\xff\xfe']:
            with self.assertRaises(ValueError):
                verify.decode(src)


    def test_legacy_entities_require_attention(self):
        self.posts[2]["record"]["entities"] = [
            {"type": "link", "value": "https://example.org/other", "index": {"start": 0, "end": 5}}]
        self.issue("review_legacy_entities", [1])

    def test_cid_must_belong_to_the_result(self):
        self.log[0] = {"action": "post", "result": {"uri": self.log[0]["uri"]}, "cid": self.log[1]["cid"]}
        with self.assertRaises(ValueError):
            self.report()

    def test_nanoseconds_preserved_at_boundary(self):
        self.data["observed_at"] = "2026-12-04T18:10:03.123456789123Z"
        self.posts[0]["record"]["createdAt"] = "2026-12-04T18:10:03.12345678912300Z"
        self.assertEqual(self.report()["status"], "checked")
        self.posts[0]["record"]["createdAt"] = "2026-12-04T18:10:03.123456789124Z"
        self.issue("check_creation_time", [4])

    def test_index_time_and_reverse_creation(self):
        self.posts[1]["indexedAt"] = "2026-12-04T18:32:00.0000001Z"
        self.posts[0]["record"]["createdAt"] = "2026-12-04T18:00:00Z"
        self.issue("check_index_time", [2])
        self.issue("check_creation_order", [4])

    def test_language_joiners_and_feature_list(self):
        self.posts[1]["record"]["text"] = self.parts[1]["text"] = "می\u200cروم"
        self.posts[0]["record"]["facets"][0]["features"].insert(
            0, {"$type": "app.bsky.richtext.facet#tag", "tag": "guide"})
        self.assertEqual(self.report()["status"], "checked")
        self.parts[3]["links"][0] += "/changed"
        self.issue("different_links", [4])


class ThreadCLI(unittest.TestCase):
    def call(self, raw, *opts, expected=0):
        res = subprocess.run([sys.executable, "-IBS", str(PROGRAM), *opts], input=raw,
                             capture_output=True, timeout=8)
        self.assertEqual(res.returncode, expected)
        self.assertEqual(res.stderr, b"")
        self.assertNotIn(b"sample-secret", res.stdout)
        info = json.loads(res.stdout)
        self.assertFalse(info["retry_authorized"])
        return info

    def test_both_modes(self):
        data = json.loads(FIXTURE.read_bytes())
        direct = self.call(FIXTURE.read_bytes(), "--strict", expected=1)
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "p"
            log = Path(tmp) / "r"
            plan.write_bytes(json.dumps(data["plan"]).encode())
            log.write_bytes(json.dumps(data["receipts"]).encode())
            other = self.call(json.dumps(data["response"]).encode(), "--plan", plan, "--receipts",
                              log, "--observed-at", data["observed_at"], "--strict", expected=1)
            self.assertEqual(other, direct)
        self.assertEqual(self.call(json.dumps(clean()).encode(), "--strict")["status"], "checked")

    def test_malformed_does_not_echo(self):
        for raw, flags in [(b"{", []), (b"{}", ["--sample-secret"]), (b"{}", ["--plan", "sample-secret"]),
                           (b'{"plan":"sample-secret"}', []), (b'{"plan":[],"plan":"sample-secret"}', []),
                           (b" "*verify.MAX_BYTES + b"{}", [])]:
            with self.subTest(flags=flags):
                self.assertEqual(self.call(raw, *flags, expected=2)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
