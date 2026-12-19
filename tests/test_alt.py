"""Ensure the offline Postiz decision table and page agree without live requests."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import alt_guide

GUIDE = ROOT / "site" / "alt"


class Reference(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []
        self.entries = {}

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        self.elements.append((tag, props))
        if tag == "option" and props["value"]:
            self.entries[props["value"]] = json.loads(props["data-info"])


class PostizReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((GUIDE / "coverage.json").read_bytes())
        cls.sources = json.loads((GUIDE / "sources.json").read_bytes())
        cls.html = alt_guide.render(lambda name: (ROOT / name).read_bytes()).decode()
        cls.page = Reference()
        cls.page.feed(cls.html)

    def test_exact_scope(self):
        releases = ["2.30.0", "2.28.0", "2.27.0", "2.26.4", "2.26.3", "2.26.2",
                    "2.26.1", "2.26.0", "2.25.3", "2.25.2"]
        self.assertEqual(self.data["versions"], releases)
        self.assertEqual(self.data["fallback"], "unknown")
        self.assertEqual(self.data["reviewed"], self.sources["reviewed"])
        self.assertNotIn("2.29.0", self.page.entries)
        self.assertNotIn("2.0.35", self.page.entries)
        self.assertIn('<option value="">Unknown or unlisted</option>', self.html)
        self.assertIn('.channels[$c].versions[$v] // "unknown"', self.html)
        self.assertIn("2.25.2", self.data["inputs"]["tags"])
        for word in ("JPEG", "drafts", "pending", "carousels", "videos"):
            self.assertIn(word, self.data["scope"])

    def test_provider_transitions_and_aliases(self):
        providers = self.data["channels"]
        self.assertEqual(len(providers), 13)
        for key, item in providers.items():
            self.assertEqual(self.page.entries[key], item)
            self.assertEqual(set(item["versions"]), set(self.data["versions"]))
            if "shared" in item:
                self.assertEqual(item["versions"], providers[item["shared"]]["versions"])
            for version, decision in item["versions"].items():
                with self.subTest(key=key, version=version):
                    if key == "pinterest":
                        self.assertEqual(item["max_utf16_if_mapped"], 500)
                        self.assertEqual(item["over_limit"], "slice")
                        old = version in ("2.25.2", "2.25.3", "2.26.0")
                        expected = "omitted" if old else "capped"
                    elif key in ("instagram", "instagram-standalone"):
                        self.assertEqual(item["max_utf16_if_mapped"], 1000)
                        self.assertEqual(item["over_limit"], "validation")
                        expected = "omitted" if version.startswith("2.25.") else "mapped"
                    elif key in ("bluesky", "mastodon", "mastodon-custom", "tumblr"):
                        expected = "mapped"
                    elif key in ("linkedin", "linkedin-page", "facebook", "x", "threads"):
                        expected = "omitted"
                    else:
                        self.assertEqual(key, "slack")
                        expected = "empty"
                    self.assertEqual(decision, expected)

    def test_pinned_code_for_every_option(self):
        used = set()
        for tag, release in self.sources["versions"].items():
            self.assertRegex(release["commit"], r"^[a-f0-9]{40}$")
            cli = tag == "2.0.35"
            self.assertEqual(release["repo"], "gitroomhq/postiz-" + ("agent" if cli else "app"))
            for blob_id in release["proof"].values():
                used.add(blob_id)
                record = self.sources["files"][blob_id]
                self.assertRegex(blob_id, r"^[a-f0-9]{40}$")
                self.assertRegex(record["path"], r"^[A-Za-z0-9/_.-]+\.ts$")
                self.assertNotIn("..", record["path"])
                self.assertFalse(record["path"].startswith("/"))
                self.assertTrue(record["lines"])
                for start, end in record["lines"]:
                    self.assertTrue(0 < start <= end)
            if cli:
                continue
            entry = self.page.entries[tag]
            self.assertEqual(entry["commit"], release["commit"])
            for key, item in self.data["channels"].items():
                record = self.sources["files"][release["proof"][key]]
                self.assertEqual(entry["files"][key], [record["path"], record["lines"]])
                if item.get("max_utf16_if_mapped") and item["versions"][tag] != "omitted":
                    main = item.get("shared", key)
                    self.assertGreaterEqual(len(entry["files"][main][1]), 2)
        self.assertEqual(used, set(self.sources["files"]))

    def test_no_form_or_external_resource(self):
        for tag, attrs in self.page.elements:
            self.assertNotIn(tag, {"input", "form", "iframe", "img", "object", "base", "embed"})
            self.assertFalse([key for key in attrs if key.startswith("on")])
            if tag == "script":
                self.assertEqual(attrs["src"], "guide.js")
            if "href" in attrs:
                url = urlsplit(attrs["href"])
                if url.netloc:
                    self.assertEqual(url.scheme, "https")
                    self.assertIn(url.hostname, ("softwarebymiles.com", "github.com"))
                    self.assertIn(attrs.get("rel"), ("canonical", None))
                    if url.path.startswith("/gitroomhq/"):
                        self.assertRegex(url.path, r"/blob/[a-f0-9]{40}/")
                        self.assertRegex(url.fragment, r"^L\d+-L\d+$")
        script = (GUIDE / "guide.js").read_text()
        for word in ["fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "innerHTML",
                     "localStorage", "sessionStorage", "cookie", "eval(", "location.", "import("]:
            self.assertNotIn(word, script)
        self.assertIn("Unknown for this worker", script)
        self.assertIn("<table>", self.html)
        self.assertNotRegex(self.html, re.compile(r"\$(channels|versions|reviewed)"))
