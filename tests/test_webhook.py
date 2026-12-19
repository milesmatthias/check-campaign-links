"""Public release table and static build checks. No Postiz or Discord requests."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import webhook_guide


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class WebhookLookup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = ROOT / "site" / "webhook"
        cls.data = json.loads((cls.files / "postiz-webhook.json").read_bytes())
        cls.page = Elements()
        cls.page.feed(webhook_guide.render(lambda name: (ROOT / name).read_bytes()).decode())
        cls.items = [a for t, a in cls.page.tags if t == "option" and "data-flow" in a]

    def test_exact_releases(self):
        expected = {
            "internal_only": "2.21.8 2.21.9 2.21.10 2.22.1 2.23.0",
            "channel_fallback": "2.24.0 2.25.0 2.25.1 2.25.2 2.25.3 2.26.0 2.26.1 2.26.2 2.26.3 2.26.4",
            "internal_if_missing": "2.27.0 2.28.0 2.30.0",
        }
        groups = {v: g for g, versions in expected.items() for v in versions.split()}
        self.assertEqual(set(self.data["groups"]), set(expected))
        self.assertEqual({v: r["group"] for v, r in self.data["releases"].items()}, groups)
        self.assertEqual({a["value"]: a["data-group"] for a in self.items}, groups)
        self.assertEqual(len(self.items), len(groups))
        self.assertEqual([a["value"] for a in self.items if "selected" in a], ["2.23.0"])
        self.assertTrue(any(t == "option" and a.get("value") == "other" for t, a in self.page.tags))

    def test_each_choice_has_its_own_pinned_evidence(self):
        for option in self.items:
            row = self.data["releases"][option["value"]]
            self.assertRegex(row["commit"], "^[a-f0-9]{40}$")
            self.assertEqual(len(row["lines"]), 10)
            urls = {}
            for field, pair in row["lines"].items():
                key = field.split("_")[0]
                path = self.data["paths"][row["workflow"] if key == "flow" else key]
                self.assertRegex(path, r"^(?:apps|libraries)/[a-zA-Z0-9./_-]+\.tsx?$")
                self.assertNotIn("..", path)
                self.assertEqual(len(pair), 2)
                self.assertTrue(0 < pair[0] <= pair[1] < 10000)
                url = self.data["source"].format(commit=row["commit"], path=path, start=pair[0], end=pair[1])
                self.assertTrue(url.startswith("https://github.com/gitroomhq/postiz-app/blob/"))
                urls[field] = url
            for name, field in (("flow", "flow_send"), ("lookup", "store_lookup"),
                                ("ui", "ui_test"), ("test", "test_endpoint")):
                self.assertEqual(option["data-" + name], urls[field])

    def test_static_and_private(self):
        ids = [attrs["id"] for _, attrs in self.page.tags if "id" in attrs]
        self.assertEqual(len(ids), len(set(ids)))
        for tag, attrs in self.page.tags:
            self.assertNotIn(tag, ("iframe", "form", "input", "embed", "object", "base"))
            if "src" in attrs:
                self.assertEqual(attrs["src"], "webhook.js")
            if tag == "link" and attrs.get("rel") == "stylesheet":
                self.assertIn(attrs["href"], ("../style.css", "webhook.css"))
        script = (self.files / "webhook.js").read_text()
        self.assertIsNone(re.search(r"fetch\s*\(|sendBeacon|XMLHttpRequest|innerHTML|localStorage|document\.cookie", script))
        self.assertLess((self.files / "postiz-webhook.json").stat().st_size, 12000)
        guide = (self.files / "index.md").read_text()
        for word in ("Hold the retry", "releaseId", "integration.id", "falsy", "Send test", "unknown"):
            self.assertIn(word, guide)
