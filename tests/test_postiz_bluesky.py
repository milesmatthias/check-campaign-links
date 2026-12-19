"""Offline tests for the standalone Postiz 2.30.0 length example."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "site" / "length"
sys.path.insert(0, str(DEMO))
import postiz_bluesky as check


def run(data, code, *args):
    payload = data if isinstance(data, bytes) else json.dumps(data).encode()
    with TemporaryDirectory() as folder:
        src = Path(folder) / "postiz_bluesky.py"
        src.write_bytes((DEMO / src.name).read_bytes())
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", str(src), *args],
                              input=payload, capture_output=True, cwd=folder, timeout=6)
        assert list(src.parent.iterdir()) == [src]
    assert proc.returncode == code and not proc.stderr, (proc.returncode, proc.stderr[:80])
    assert b"private-fixture" not in proc.stdout.lower()
    return json.loads(proc.stdout)


class PostizBlueskyLength(unittest.TestCase):
    def test_published_three_way_example(self):
        data = json.loads((DEMO / "schedule.json").read_bytes())
        plain, paragraph, edited = [p["value"][0]["content"] for p in data["posts"]]
        self.assertEqual(plain, paragraph[3:-4].replace("&amp;", "&"))
        self.assertEqual(plain.replace("free place", "free spot"), edited)
        actual = run(data, 1)
        self.assertEqual(actual, json.loads((DEMO / "result.json").read_bytes()))
        self.assertEqual([r["postiz_units"] for r in actual["results"]], [301, 297, 300])
        self.assertEqual([r["remaining"] for r in actual["results"]], [-1, 3, 0])

    def test_escaping_and_utf16(self):
        for copy, units, extra in [
                ("🧑🏽‍🎨", 7, 0), ("🍐 and e\u0301", 9, 0),
                ("A\u00a0B & C", 16, 9), ("A &amp; B", 9, 4),
                ("<p>A &amp; B</p><p>C</p>", 7, 0), ("1 < 2 > 1", 15, 6),
                ("<p>🍦</p><p>🍦</p>", 5, 0), ("x" * 292 + "&foo&bar", 308, 8),
                ("<p>🐈" + "x" * 298 + "</p>", 300, 0),
                ("x" * 299 + "🎵", 301, 0)]:
            with self.subTest(units=units):
                r = check.measure(copy)
                self.assertEqual((r["postiz_units"], r["escape_extra"]), (units, extra))
                self.assertEqual(r["status"], "over" if units > 300 else "within")

    def test_uncertain_never_passes(self):
        for content in ("", " ", "<p></p>", "<div>hello</div>", "<p>x</p> <p>y</p>",
                        "x<br>y", "A\r\nB", "A\x00B", "A&#38;B", "\ud800", "&copy;",
                        "<p>A &amp;lt; B</p>", "<p><strong>x</strong></p>", "<a>text</a>"):
            r = check.measure(content)
            self.assertEqual(r["status"], "review")
            self.assertNotIn("postiz_units", r)

    def test_single_candidate_and_private_report(self):
        r = run({"content": "private-fixture https://example.org/private-fixture?x=1&y=2",
                 "platform": "bluesky", "integrationId": "private-fixture"}, 0)
        self.assertEqual(r["results"][0]["status"], "within")
        run({"content": "private-fixture", "platform": "x"}, 2)

    def test_mixed_schedule_and_thread_positions(self):
        d = {"type": "now", "posts": [
            {"settings": {"__type": "x"}, "value": [{"content": "A"}]},
            {"value": [{"content": "A"}, {"content": "🍏" * 151}]},
            {"integration": {"providerIdentifier": "bluesky"}, "value": [{"content": "B"}]},
        ]}
        r = run(d, 1)["results"]
        self.assertEqual([x["status"] for x in r], ["review", "review", "within"])
        self.assertEqual(run(d, 1, "--post", "1")["results"][0]["reason"], "confirm_bluesky")
        self.assertEqual(run(d, 0, "--post", "3")["selected_post"], 3)
        r = run(d, 1, "--post", "2")["results"]
        self.assertEqual([(i["post"], i["item"], i["status"]) for i in r],
                         [(2, 1, "within"), (2, 2, "over")])
        run(d, 2, "--post", "4")
        run(d, 2, "--post", "0")

    def test_malformed_or_oversized_input(self):
        for data in [b'{"content":"ok","content":"private-fixture"}', b'{', b"[]", b"\xff",
                     b'{"content":"foo","n":NaN}', b'[' * 4000, b" " * (check.MAX_INPUT + 1),
                     {"content": "private-fixture", "posts": []}, {"content": None},
                     {"type": "draft", "posts": [{}]}, {"type": "schedule", "posts": []},
                     {"type": "now", "posts": [{"platform": "bluesky", "value": []}]}]:
            self.assertEqual(run(data, 2)["error"], "invalid_input")

    def test_batch_size_limits(self):
        item = {"platform": "bluesky", "value": [{"content": "Coffee"}] * check.MAX_ITEMS}
        self.assertEqual(len(check.inspect({"type": "now", "posts": [item]})["results"]), 1000)
        for posts in ([item, {}], [{}] * 101):
            with self.assertRaises(ValueError):
                check.inspect({"type": "now", "posts": posts})
