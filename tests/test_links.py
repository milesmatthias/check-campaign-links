import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "check-campaign-links"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL / "scripts"))
import check


def fixture(name):
    return json.loads((SKILL / ("references/" + name + ".json")).read_text())


def run_cli(raw, code=0):
    out = subprocess.run([sys.executable, "-B", "scripts/check.py"], input=raw, cwd=SKILL, capture_output=True, timeout=4)
    if out.returncode != code or out.stderr:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class Plan(unittest.TestCase):
    def setUp(self):
        self.q = fixture("plan")

    def test_first_example(self):
        q = copy.deepcopy(self.q)
        r = check.plan(q)
        self.assertEqual(q, self.q)
        self.assertEqual(r["counts"], {"no_known_link_conflict": 8, "verify": 12})
        self.assertFalse(r["account_checked"])

    def test_hold_parent(self):
        self.q["posts"][0]["group"] = "thread"
        self.q["posts"][1].update(group="thread", format="x_reply", link="link_only")
        r = check.plan(self.q)
        self.assertEqual(r["counts"], {"no_known_link_conflict": 7, "verify": 12, "hold": 1})
        self.assertEqual(r["rows_by_reason"]["hold"]["review_entire_dependent_group"], ["X01"])

    def test_known_setting_and_reply(self):
        self.q["route"].update(version="2.27.0", stripping="on")
        self.q["posts"][1].update(format="x_reply", link="link_only")
        r = check.plan(self.q)
        self.assertEqual(r["counts"]["hold"], 12)
        self.assertEqual(r["rows_by_reason"]["hold"]["url_only_may_be_empty"], ["X02"])
        self.q["route"]["stripping"] = "off"
        self.assertEqual(check.plan(self.q)["counts"], {"no_known_link_conflict": 20})

    def test_tags_comment_and_article(self):
        tags = ("v2.25.3", "v2.26.0", "v2.26.1", "v2.26.2", "v2.26.3", "v2.26.4", "v2.27.0")
        for tag in tags:
            self.q["route"].update(deployment="self_hosted", version=tag[1:], stripping="on")
            self.q["posts"] = [dict(id="A", format="x_article", link="link"),
                             dict(id="B", format="linkedin_comment", link="link_with_underscore"),
                             dict(id="C", format="x_post", link="link")]
            r = check.plan(self.q)
            self.assertEqual(r["counts"]["hold"], 1 if tag in ("v2.26.3", "v2.26.4", "v2.27.0") else 3)
            self.assertIn(tag, r["sources"]["x_source"])
        self.q["route"].update(version="unverified", stripping="unknown")
        self.assertEqual(check.plan(self.q)["counts"], {"verify": 3})

    def test_adaptlypost(self):
        self.q["route"] = {"service": "adaptlypost", "appsumo_tier": "1", "method": "bulk", "available": 200}
        result = check.plan(self.q)
        self.assertEqual(result["counts"]["hold"], 12)
        self.assertEqual(result["credits_for_supported_rows"]["needed_if_preserved"], 256)
        self.assertEqual(result["proposal_if_single_keep_confirmed"]["hold_for_credits"], ["X16", "X18", "X20"])
        self.q["route"]["method"] = "single_keep"
        self.assertEqual(check.plan(self.q)["counts"], {"no_known_link_conflict": 17, "hold": 3})
        self.q["route"]["method"] = "single_default"
        self.assertEqual(check.plan(self.q)["counts"]["hold"], 12)
        self.q["route"].pop("available")
        self.q["route"]["method"] = "single_keep"
        self.assertEqual(check.plan(self.q)["counts"], {"verify": 20})

    def test_shared_pool(self):
        self.q["route"] = {"service": "upload-post", "addon": "active", "remaining": 11}
        self.q["posts"][-1].update(format="x_reply", link="link_only")
        r = check.plan(self.q)
        self.assertEqual(r["counts"], {"no_known_link_conflict": 19, "hold": 1})
        self.assertEqual(r["rows_by_reason"]["hold"]["url_only_reply_refused"], ["X20"])
        self.q["route"]["remaining"] = 12
        self.assertEqual(check.plan(self.q)["counts"], {"no_known_link_conflict": 20})
        self.q["route"].pop("remaining")
        self.assertEqual(check.plan(self.q)["counts"]["verify"], 12)
        self.q["route"]["addon"] = "absent"
        self.assertEqual(check.plan(self.q)["counts"]["hold"], 12)

    def test_unsupported(self):
        for route in [{"service": "adaptlypost", "appsumo_tier": "2", "method": "bulk"},
                      {"service": "upload-post", "addon": "active", "remaining": 12}]:
            self.q["route"] = route
            self.q["posts"][0]["format"] = "linkedin_comment"
            self.assertEqual(check.plan(self.q)["rows_by_reason"]["verify"][check.UNSUPPORTED], ["X01"])

    def test_invalid_shapes(self):
        for route in [{"service": "upload-post", "addon": "absent", "remaining": 12},
                      {"service": "upload-post", "addon": "active", "remaining": True},
                      {"service": "upload-post", "addon": "active", "remaining": 51},
                      {"service": "postiz", "deployment": "hosted", "stripping": "false"},
                      {"service": "adaptlypost", "appsumo_tier": "1", "available": -1, "method": "bulk"},
                      {"service": "another-service"}]:
            with self.assertRaises(ValueError):
                check.plan(dict(self.q, route=route))
        self.q["posts"].append(self.q["posts"][0])
        with self.assertRaises(ValueError):
            check.plan(self.q)

    def test_exhaustive(self):
        # All subsets of the four supported formats for every documented service.
        for route in [{"service": "adaptlypost", "appsumo_tier": "1", "method": "single_keep", "available": 20},
                      {"service": "postiz", "deployment": "hosted"},
                      {"service": "upload-post", "addon": "active", "remaining": 1}]:
            for mask in range(1, 16):
                for kind in check.KINDS:
                    rows = [dict(id="r" + str(i), format=f, link=kind) for i, f in enumerate(check.FORMATS) if mask & (1 << i)]
                    r = check.plan(dict(check="plan", route=route, posts=rows))
                    ids = [rid for status in r["rows_by_reason"].values() for bucket in status.values() for rid in bucket]
                    self.assertCountEqual(ids, [row["id"] for row in rows])


class Saved(unittest.TestCase):
    def setUp(self):
        self.q = fixture("saved")
        self.post = self.q["response"]["posts"][1]
        self.target = self.q["expected"][0]["url"]

    def test_saved_example(self):
        r = check.stored(self.q)
        self.assertEqual(r["counts"], {"hold": 12})
        self.assertEqual(r["stored_rows_outside_manifest"], 8)

    def test_saved_parent(self):
        self.q["expected"][0]["group"] = "thread"
        self.q["expected"].append(dict(id="X01", integration_id="sample", url=None, group="thread"))
        r = check.stored(self.q)
        self.assertEqual(r["counts"], {"hold": 13})
        self.assertEqual(r["rows_by_reason"]["hold"]["review_entire_dependent_group"], ["X01"])
        self.post["content"] = self.target
        self.assertEqual(check.stored(self.q)["counts"], {"hold": 11, "no_known_link_conflict": 1, "stored_text_match": 1})

    def test_equal_and_private(self):
        self.post["content"] = "New now " + self.target + "\n"
        raw = json.dumps(self.q).encode()
        r = run_cli(raw)
        self.assertEqual(r["counts"], {"hold": 11, "stored_text_match": 1})
        self.assertNotIn("example.org", json.dumps(r))
        self.assertNotIn("New now", json.dumps(r))

    def test_escaping(self):
        text = self.target.replace("_", "\\_")
        self.assertEqual(check.inspect_text(text, self.target), ("hold", "escaped_underscore_observed"))
        for t in [self.target + ".", self.target + "#fragment", "<a>" + self.target + "</a>", self.target.replace("&", "&amp;"),
                  "a\u200b" + self.target, self.target + "-other"]:
            self.assertEqual(check.inspect_text(t, self.target)[0], "verify")
        for t in ["https://example.org/other", self.target.split("?")[0], self.target.replace("/go/", "/redirect/")]:
            self.assertEqual(check.inspect_text(t, self.target)[0], "hold")

    def test_review_markup_and_ambiguity(self):
        for pattern in ["Shop [ {} ](https://example.org/other)", "```\n{}\n```", "    {}", "~~~\n{}",
                        "{} https://example.org/other", "{} www.example.org", "See {} or example.org/about",
                        "{} &#60;b&#62;", "{} \x00"]:
            self.assertEqual(check.inspect_text(pattern.format(self.target), self.target)[0], "verify")
        self.assertEqual(check.inspect_text(self.target + " " + self.target, self.target)[0], "verify")
        self.assertEqual(check.inspect_text("Today\n" + self.target, self.target)[0], "stored_text_match")

    def test_wrong_channel(self):
        self.post["content"] = self.target
        self.post["integration"]["providerIdentifier"] = "linkedin"
        self.assertEqual(check.stored(self.q)["counts"]["verify"], 1)
        self.post["integration"] = dict(id="another", providerIdentifier="x")
        self.assertEqual(check.stored(self.q)["counts"]["verify"], 1)
        self.q["response"]["posts"] = [self.post, self.post]
        self.assertEqual(check.stored(self.q)["counts"], {"verify": 12})

    def test_rejected_inputs(self):
        for token in ["file:///etc/hosts", "https://test@example.org/", "https://bad host/", "https://example.org:8080", "not-a-url"]:
            with self.assertRaises(ValueError):
                check.public_url(token)
        for raw in [b'{"check":"a","check":"b"}', b'{"check":NaN}', b'{"check":"plan","route":{"test":"private"}}',
                    b'{"check":[]}', b'\xff', b"[" + b" " * check.LIMIT + b"]"]:
            r = run_cli(raw, 2)
            self.assertEqual(r["assessment"], "invalid")
            self.assertNotIn("private", str(r))


class Forecast(unittest.TestCase):
    def test_partial_and_complete(self):
        q = fixture("forecast")
        r = check.forecast(q)
        self.assertEqual(r["assessment"], "verify_incomplete")
        self.assertEqual(r["unidentified_uncovered_count"], 11)
        q["summary"].update(covered=49, uncovered=1, credits_needed=None)
        self.assertEqual(check.forecast(q)["assessment"], "hold_listed")
        q["summary"].update(covered=50, uncovered=0, uncovered_ids=[])
        self.assertEqual(check.forecast(q)["assessment"], "none_flagged_in_forecast")

    def test_credit_contradiction(self):
        q = fixture("forecast")
        q["summary"].update(covered=50, uncovered=0, uncovered_ids=[])
        self.assertEqual(check.forecast(q)["assessment"], "verify_credit_discrepancy")

    def test_invalid_total(self):
        for change in [dict(covered=40), dict(uncovered_ids=["X", "X"]), dict(uncovered=-3), dict(credits_needed=False)]:
            q = fixture("forecast")
            q["summary"].update(change)
            with self.assertRaises(ValueError):
                check.forecast(q)


if __name__ == "__main__":
    unittest.main()
