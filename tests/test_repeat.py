"""One proposed post or an additional windowed comparison. Fictional, offline inputs only."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/check-campaign-links/scripts"))
from offline_mcp import execute
from queue_scan import repeat_text, scan_tool


WHEN = "2027-01-01T03:15:00"
NOW = datetime(2027, 1, 1, 2, 55, tzinfo=timezone.utc)
DAY = timedelta(days=1)
ALIAS = "privateProfile"
INTENT = dict(platform="facebook", integrationId=ALIAS, publishDate="2026-12-31T22:15:00-05:00",
              content="Café tickets at 4. https://example.org/b?utm_source=private")
ALT = "CAFE\u0301\n  tickets\u00a0at 4.  https://example.org/a?utm_source=test"


def row(key, seconds=0, **changes):
    stamp = (datetime.fromisoformat(WHEN) + timedelta(seconds=seconds)).isoformat()
    saved = dict(id=key, platform="facebook", integrationId=ALIAS, publishDate=stamp,
                 content=ALT, state="QUEUE", error=None, note=None)
    return {**saved, **changes}


def payload(*posts, **opts):
    return {"output": {"posts": list(posts)}, **opts}


def scan(data, counts=False, fresh=None):
    return scan_tool(data, counts, fresh, NOW)


def candidate(*posts, **opts):
    return scan(payload(*posts, candidate=INTENT, **opts))


def nested(entry, **extra):
    item = dict(entry)
    item["integration"] = dict(id=item.pop("integrationId"), providerIdentifier=item.pop("platform"))
    item["publishDate"] += "Z"
    return {**item, **extra}


class ProposedPost(unittest.TestCase):
    def test_proposal_is_not_a_saved_job(self):
        earlier = row("past", -86400, state="PUBLISHED")
        later = row("future", 4*86400)
        nearby = row("soon", 599, content="New")
        r = candidate(earlier, later, nearby, within_minutes=10)
        self.assertEqual(r["check"], "postiz_candidate")
        self.assertEqual(r["warnings"], {"repeat_published_before": ["past"],
                                         "repeat_queued_after": ["future"], "nearby_times": ["soon"]})
        self.assertEqual(r["unresolved"], {})
        self.assertEqual(r["saved_rows"], 3)
        self.assertEqual(r["repeat_days"], 7)
        self.assertFalse(r["range_verified"] or r["retry_authorized"] or r["delivery_verified"])
        self.assertEqual(r, candidate(nearby, earlier, later, within_minutes=10))
        self.assertFalse(candidate(earlier, later, repeat_days=2)["warnings"].get("repeat_queued_after"))
        self.assertNotIn("future", str(candidate(later, repeat_days=3)))

    def test_scope_is_one_profile_and_service(self):
        good = row("price", 35, content="Café tickets at 5.")
        others = [row("draft", state="DRAFT"), row("profile", integrationId="other"),
                  row("platform", platform="x"), row("old", -604801, state="PUBLISHED"),
                  row("extra", 604801, error="private"), row("other", 1, content="Café tickets are not at 4.")]
        r = candidate(*others, good)
        self.assertEqual(r["copy_comparisons"], 2)
        self.assertEqual(r["status"], "checked")
        self.assertEqual(r["warnings"], {})
        self.assertEqual(r["unresolved"], {})
        self.assertFalse(r["range_verified"])
        self.assertIn("no_comparable_posts", candidate(*others[:-1])["limitations"])
        self.assertEqual(candidate()["status"], "attention")

    def test_edges_exact_proposed_vs_truncated_list(self):
        p = row("low", -604800, state="PUBLISHED")
        q = row("high", 604800)
        r = candidate(p, q, row("same"), row("lt", -600), row("gt", 600), within_minutes=10)
        self.assertEqual(r["warnings"]["repeat_published_before"], ["low"])
        self.assertEqual(r["warnings"]["same_second"], ["same"])
        self.assertEqual(r["unresolved"], {"repeat_window_precision": ["high"], "gap_precision_unknown": ["lt"]})
        self.assertNotIn("nearby_times", r["warnings"])
        half = {**INTENT, "publishDate": WHEN + ".500Z"}
        r = scan(payload(p, q, row("a", -600), row("b", 600), candidate=half, within_minutes=10))
        self.assertEqual(r["unresolved"]["repeat_window_precision"], ["high", "low"])
        self.assertEqual(r["unresolved"]["gap_precision_unknown"], ["a", "b"])

    def test_evidence_is_not_permission_or_copy_clearance(self):
        notices = [row("bad", state="ERROR", error="private"), row("note", 60, note="private", content="Other"),
                   row("missing", 61, content=" "), row("opaque", 100, content="https://example.org"),
                   row("twice", 62), row("twice", 63)]
        r = candidate(*notices)
        self.assertEqual(r["warnings"], {})
        self.assertEqual(r["unresolved"], {"provider_note": ["note"], "error_state": ["bad"],
                                          "provider_error": ["bad"], "repeat_copy_unavailable": ["missing","opaque"],
                                          "ambiguous_saved_id": ["twice"]})
        unavailable = scan(payload(row("time"), candidate={**INTENT, "content": "https://example.org"}))
        self.assertIn("proposal_copy_unavailable", unavailable["limitations"])
        self.assertEqual(unavailable["warnings"], {"same_second": ["time"]})
        self.assertFalse(unavailable["retry_authorized"])

    def test_clock_guard_and_schema(self):
        p = payload(row("a"), candidate=INTENT, as_of=NOW.isoformat())
        self.assertEqual(scan(p, fresh=1)["time_basis"], "clock_checked")
        stale = {**p, "as_of": (NOW - DAY).isoformat()}
        self.assertEqual(scan(stale, fresh=1)["status"], "unusable_time")
        past = {**p, "candidate": {**INTENT, "publishDate": NOW.isoformat()}}
        self.assertEqual(scan(past, fresh=1)["status"], "time_passed")
        self.assertIn("proposal_time_passed", scan(past)["limitations"])
        for bad in [None, False, 0, 91, -1, 1.1, "7"]:
            with self.assertRaises(ValueError):
                scan({**p, "repeat_days": bad})
        for bad in [None, {}, {**INTENT,"id":"x"}, {**INTENT,"publishDate": WHEN},
                    {**INTENT,"platform":"bad name"}, {**INTENT,"content":None}]:
            with self.assertRaises(ValueError):
                scan({**p, "candidate": bad})

    def test_counts_hide_every_id_and_field_in_mcp(self):
        data = payload(row("privateA", 60), row("privateB", 300, state="ERROR", error="private"),
                       candidate=INTENT, counts_only=True)
        response = execute("scan_postiz_queue", data, None)
        self.assertFalse(response["isError"])
        r = response["structuredContent"]
        self.assertEqual(r["warnings"], {"repeat_queued_after":1})
        self.assertEqual(r["unresolved"], {"error_state":1,"provider_error":1})
        for key in ("private", "example.org", "tickets", "facebook", "2026-12-31"):
            self.assertNotIn(key, json.dumps(response))
        self.assertTrue(execute("scan_postiz_queue", {**data, "candidate": None}, None)["isError"])

    def test_normalization_is_conservative(self):
        self.assertEqual(repeat_text(INTENT["content"]), repeat_text(ALT))
        self.assertEqual(repeat_text("one\ttwo HTTP://example.org/path?q=1#test"), "one two")
        for text in ["https://example.org", " ", "🚀", "hi\u200bthere", "x\u0300"*40000, "e"+"\u0300"*129]:
            self.assertIsNone(repeat_text(text))
        for text in ["onetwo", "one two!", "one two https://", "one two <https://example.org>",
                     "one two https://[not-host", "one two https://user@example.org",
                     "one two https://example.org:abc", "one two https://example.org/x,"]:
            self.assertNotEqual(repeat_text(text), "one two")

    def test_boundary_and_authority_of_link_tokens(self):
        for link in ("https://example.org/O'Brien_(2027)", "https://example.org/promo(2)/details", "https://example.org:8443/22",
                     "http://[::1]/test", "https://café.example/a%20b"):
            self.assertEqual(repeat_text("Sale "+link),"sale")
        for link in ("https://example.org|20%", "https://example.org/unclosed(",
                     "https://example.org/year)2027", "https://example.org/offer|20%25",
                     "https://test.example:90:", "https://example.org/20%", "https://x..example/1"):
            self.assertNotEqual(repeat_text("Sale "+link),"sale")
        self.assertNotEqual(repeat_text("Sale https://example.org|20%"),repeat_text("Sale https://example.org|50%"))

    def test_apostrophe_in_a_stand_alone_url_path(self):
        check = scan(payload(row("A", -3600, content="Sale https://example.org/O'Brien_(2027)"),
                             candidate={**INTENT, "content":"Sale"}))
        self.assertEqual(check["warnings"], {"repeat_queued_before":["A"]})

    def test_warnings_remain_with_the_profile_that_received_them(self):
        a = row("shared", 600)
        b = row("shared", 300, state="ERROR", error="private", integrationId="other", note="private")
        for pair in ((a,b), (b,a)):
            self.assertEqual(candidate(*pair)["unresolved"],{"ambiguous_saved_id":["shared"]})
        same = {**b,"integrationId":ALIAS}
        self.assertEqual(set(candidate(a,same)["unresolved"]),
                         {"ambiguous_saved_id","error_state","provider_error","provider_note"})

    def test_overdue_at_fractional_second_is_uncertain(self):
        post = row("p",-1200,content="Offer")
        stamp = NOW.replace(microsecond=250000).isoformat()
        self.assertEqual(candidate(post,as_of=stamp)["unresolved"],{"due_time_precision_unknown":["p"]})
        self.assertEqual(scan(payload(post,as_of=stamp))["exceptions"],{"due_time_precision_unknown":["p"]})
        edge = NOW.replace(microsecond=999999).isoformat()
        self.assertEqual(candidate(post,as_of=edge)["unresolved"],{"due_time_precision_unknown":["p"]})
        self.assertEqual(scan(payload(post,as_of=edge))["exceptions"],{"due_time_precision_unknown":["p"]})
        next_second = (NOW+timedelta(seconds=1)).isoformat()
        self.assertEqual(candidate(post,as_of=next_second)["unresolved"],{"mistimed_or_overdue":["p"]})
        self.assertEqual(scan(payload(post,as_of=next_second))["exceptions"],{"mistimed_or_overdue":["p"]})

    def test_all_entry_points_and_nested_evidence(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"private.json"
            path.write_text(json.dumps(INTENT))
            a = row("A", -604800, state="PUBLISHED")
            b = row("B", 604800)
            def invoke(script, args, data, code=1):
                p = subprocess.run([sys.executable,"-IBS",ROOT/script,*args,"--strict"],cwd=tmp,
                                   input=json.dumps(data).encode(),capture_output=True,timeout=8)
                self.assertEqual(p.returncode,code,(p.stdout[:120], p.stderr[:100]))
                self.assertFalse(p.stderr)
                self.assertNotIn(b"private",p.stdout)
                self.assertNotIn(b"example.org",p.stdout)
                return json.loads(p.stdout)
            plain = payload(a,b,candidate=INTENT)
            self.assertEqual(invoke("campaign.py", ["scan"], plain), scan(plain))
            args = ["--scan","--candidate",str(path)]
            for script in ("skills/audit-postiz-queue/audit_calendar.py","examples/audit_calendar.py"):
                self.assertEqual(invoke(script, args+["--postiz-tool"], payload(a,b)),scan(plain))
                r = invoke(script,args,{"posts":[nested(a),nested(b),nested(row("C",-5,state="ERROR"),releaseId="private"),
                                                nested(row("D"), intervalInDays=7),nested(row("bad"),publishDate="x")]})
                self.assertEqual(r["warnings"],{"repeat_published_before":["A"],"repeat_queued_after":["B"],
                                                "repeat_publication_reference_before":["C"]})
                self.assertEqual(r["unresolved"], {"publication_reference":["C"],"recurring_post":["D"],
                                                    "unconfirmed_time":["bad"],"error_state":["C"]})
                recurring = nested(row("shared", -600),intervalInDays=1)
                other = nested(row("shared",600,integrationId="another",error="private"))
                r = invoke(script,args,{"posts":[recurring,other]})
                self.assertEqual(r["unresolved"], {"ambiguous_saved_id":["shared"],"recurring_post":["shared"]})
                previous = nested(row("done", -15, content="Another", state="PUBLISHED"), releaseId="private")
                r = invoke(script,args,{"posts":[previous]},code=0)
                self.assertEqual(r["unresolved"], {})
                conflict = nested(row("conflict",60),releaseId="private")
                r = invoke(script,args,{"posts":[conflict]})
                self.assertEqual(r["warnings"], {"repeat_queued_after":["conflict"]})
                self.assertEqual(r["unresolved"], {"publication_reference":["conflict"]})
                invoke(script, args+["--repeat-days","0"],{"posts":[]},2)
                invoke(script, ["--candidate",str(path)],{"posts":[]},2)
                invoke(script, ["--scan","--candidate",str(Path(tmp)/"missing")],{"posts":[]},2)
            self.assertEqual(path.read_text(),json.dumps(INTENT))
            for bad in ['{}','null','{"k":1,"k":2}', 'a'*(2*1024*1024+1)]:
                path.write_text(bad)
                invoke("skills/audit-postiz-queue/audit_calendar.py",args,{"posts":[]},2)


class AdditionalWindow(unittest.TestCase):
    def test_opt_in_keeps_full_list_exact_groups(self):
        p = payload(row("a", -86400, state="PUBLISHED"),
                    row("b", content=INTENT["content"]), row("c", 60), row("d", 30*86400))
        baseline = scan(p)
        self.assertNotIn("repeat_days",baseline)
        self.assertEqual(baseline["groups"],{"repeated_queued_text":[["c","d"]],
                                               "possible_prior_publication":[["a","c","d"]]})
        r = scan({**p,"repeat_days":7})
        self.assertEqual(r["groups"]["repeat_queued"],[["b","c"]])
        self.assertEqual(r["groups"]["repeat_publication"],[["a","b"],["a","c"]])
        for key,groups in baseline["groups"].items():
            self.assertEqual(r["groups"][key],groups)
        self.assertEqual(r,scan(payload(*reversed(p["output"]["posts"]),repeat_days=7)))

    def test_boundaries_and_excluded_rows(self):
        data = payload(row("a",-604800,state="PUBLISHED"),row("b"),row("c",604800),
                       row("d",1,content=""),row("e",2,state="DRAFT"),repeat_days=7)
        r = scan(data)
        self.assertEqual(r["groups"]["repeat_window_precision"],[["a","b"],["b","c"]])
        self.assertEqual(r["exceptions"]["repeat_copy_unavailable"],["d"])
        self.assertEqual(scan(data, True)["groups"]["repeat_window_precision"],2)

    def test_matches_slow_all_pairs_oracle_for_affected_queued_ids(self):
        rng = random.Random(29)
        for _ in range(100):
            rows = [row(str(i),rng.randint(-150,150)*3600,state=rng.choice(("QUEUE","PUBLISHED","DRAFT")),
                        content=rng.choice((ALT,INTENT["content"],"New","Fresh")),integrationId=rng.choice(("p","q")))
                    for i in range(28)]
            r = scan(payload(*rows, repeat_days=1))
            expected = set()
            for a in rows:
                if a["state"]!="QUEUE":
                    continue
                for b in rows:
                    if a["id"]==b["id"] or b["state"]=="DRAFT" or a["integrationId"]!=b["integrationId"]:
                        continue
                    if abs(datetime.fromisoformat(a["publishDate"])-datetime.fromisoformat(b["publishDate"]))>DAY:
                        continue
                    if repeat_text(a["content"])==repeat_text(b["content"]):
                        expected.add(a["id"])
            found = set()
            for key in ("repeat_queued","repeat_publication","repeat_window_precision"):
                found.update(r["exceptions"].get(key,[]))
            self.assertEqual(found,expected)

    def test_dense_window_has_bounded_pair_output(self):
        data = payload(*(row("private"+str(i),i) for i in range(3000)),repeat_days=1)
        r = scan(data,True)
        self.assertEqual(r["groups"]["repeat_queued"],2999)
        self.assertEqual(r["queued_ids_to_review"],3000)
        self.assertLess(len(json.dumps(r)),2200)
        self.assertNotIn("private",json.dumps(r))


if __name__ == "__main__":
    unittest.main()
