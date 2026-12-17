"""Offline regression tests for exact, changed, and inconclusive delivery records."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1] / "skills" / "check-campaign-links"
sys.path.insert(0, str(ROOT / "scripts"))
import receipts


class Delivery(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "references/receipts.json").read_text())
        self.first = self.data["expected"][0]
        self.ptr = self.data["attempts"][0]
        self.row = self.data["response"]["posts"][0]
        self.record = self.row["record"]
        self.link = self.record["facets"][0]

    def result(self):
        r = receipts.evaluate(self.data)
        self.assertFalse(r["retry_authorized"])
        self.assertNotIn("https://", json.dumps(r))
        self.assertNotIn("did:", json.dumps(r))
        self.assertNotIn("Read the news", json.dumps(r))
        return r

    def first_has(self, reason):
        self.assertIn("C01", self.result()["by_reason"][reason])

    def test_three_distinct_actions(self):
        data = self.result()
        self.assertEqual(data["counts"], dict(observed=1, different=1, unresolved=1))
        self.first_has("record_found_despite_error")
        self.assertEqual(data["by_reason"]["publication_claim_needs_review"], ["C02"])
        self.assertEqual(data["by_reason"]["text_link_changed"], ["C02"])
        self.assertEqual(data["by_reason"]["record_missing_or_ambiguous"], ["C03"])

    def test_freshness_and_time_offsets(self):
        self.data["observed_at"] = "2026-12-17T02:45:00-07:00"
        self.first_has("supplied_fields_match")
        self.data["observed_at"] = "2026-12-17T02:44:59-07:00"
        self.assertEqual(self.result()["counts"]["unresolved"], 3)
        self.data["observed_at"] = "2026-12-17T09:55:01Z"
        with self.assertRaises(ValueError):
            self.result()

    def test_outside_intended_window(self):
        for time in ("2026-12-16T09:34:59Z", "2026-12-17T09:54:01Z"):
            self.record["createdAt"] = time
            self.first_has("outside_expected_time")
        self.record["createdAt"] = "2026-12-17T09:51Z"
        self.first["until"] = "2026-12-17T09:50Z"
        self.first_has("outside_expected_time")

    def test_ambiguous_or_missing(self):
        self.data["response"]["posts"].append(deepcopy(self.row))
        self.first_has("record_missing_or_ambiguous")
        self.data["response"]["posts"] = [self.data["response"]["posts"][1]]
        self.ptr["uri"] = None
        self.first_has("no_record_id")

    def test_ambiguous_attempts(self):
        self.data["attempts"].append(deepcopy(self.ptr))
        self.first_has("supplied_fields_match")
        self.data["attempts"][-1]["uri"] = self.data["attempts"][2]["uri"]
        self.first_has("more_than_one_record_id")
        self.assertEqual(self.result()["by_reason"]["record_id_reused"], ["C03"])

    def test_wrong_account(self):
        self.first["account"] = "did:plc:" + "b" * 24
        self.first_has("receipt_points_to_another_account")

    def test_author_id_mismatch(self):
        self.row["author"]["did"] = "did:plc:" + "b" * 24
        self.first_has("unconfirmed_author")

    def test_fragment_query_and_lookalikes(self):
        original = self.first["url"]
        for new in (original + "#post", original.replace("winter", "summer"),
                    original.replace("utm_source", "utm%5Fsource"), original.replace(".org", ".org.invalid")):
            self.link["features"][0]["uri"] = new
            self.first_has("text_link_changed")

    def test_copy_optional(self):
        self.record["text"] += " later"
        self.first_has("copy_changed")
        del self.first["text"]
        self.first_has("supplied_fields_match")

    def test_absent_and_multi_link(self):
        self.link["index"]["byteStart"] = 0
        self.link["index"]["byteEnd"] = 4
        another = deepcopy(self.link)
        another["index"] = {"byteStart": 5, "byteEnd": 18}
        self.record["facets"].append(another)
        self.first_has("multiple_text_links")
        self.record["facets"] = []
        self.first_has("no_structured_text_link")

    def test_byte_ranges(self):
        self.link["index"]["byteStart"] = 1
        self.first_has("invalid_record_or_link_ranges")
        self.link["index"]["byteStart"] = 5
        self.record["facets"].append(deepcopy(self.link))
        self.first_has("invalid_record_or_link_ranges")

    def test_media(self):
        self.first["media"] = "video"
        self.first_has("unconfirmed_media")
        self.record["embed"] = {"$type": "app.bsky.embed.video", "video": {"ref": {"$link": "sample"}}}
        self.first_has("supplied_fields_match")
        self.first["media"] = "images"
        self.first_has("unconfirmed_media")
        self.record["embed"] = {"$type": "app.bsky.embed.recordWithMedia",
                              "media": {"$type": "app.bsky.embed.images", "images": [{"image": {}}]}}
        self.first_has("unconfirmed_media")
        self.record["embed"]["media"]["images"][0]["image"] = {"ref": {"$link": "sample"}}
        self.first_has("supplied_fields_match")

    def test_counts_only(self):
        report = receipts.evaluate(self.data, True)
        self.assertNotIn("C01", json.dumps(report))
        self.assertEqual(report["by_reason"]["supplied_fields_match"], 1)

    def test_unassigned_uri_and_duplicate_approval(self):
        self.data["attempts"].pop(0)
        with self.assertRaises(ValueError):
            self.result()
        self.data["attempts"].append(self.ptr)
        self.data["expected"].append(self.first)
        with self.assertRaises(ValueError):
            self.result()

    def test_malformed_input_fails_without_echo(self):
        for raw in [b'{"private":"secret","private":5}', b'{"expected":NaN}', b'[', b'{"as_of":false}']:
            cli = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/receipts.py")],
                               input=raw, capture_output=True, timeout=5)
            self.assertEqual(cli.returncode, 2)
            self.assertNotIn(b"secret", cli.stdout)
            self.assertFalse(json.loads(cli.stdout)["retry_authorized"])
            self.assertEqual(cli.stderr, b"")


if __name__ == "__main__":
    unittest.main()
