"""Verify the read-only skill inventory in source plugin distributions."""
import json
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


class Plugins(unittest.TestCase):
    def test_plugin_roots(self):
        base = read("gemini-extension.json")
        self.assertEqual(set(base), {"name", "version", "description"})
        self.assertRegex(base["version"], r"^\d+\.\d+\.\d+$")
        for manifest in ("plugin.json", ".claude-plugin/plugin.json"):
            plugin = read(manifest)
            self.assertEqual({k: plugin[k] for k in base}, base)
            self.assertFalse(set(plugin) & {"hooks", "mcpServers", "skills"})
        self.assertEqual(set(read("plugin.json")["extensions"]["com.openai"]), {"interface"})
        self.assertCountEqual([p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")],
                              [base["name"], "audit-postiz-queue", "reconcile-postiz-timeout", "verify-bluesky-thread",
                               "check-postiz-bluesky-length", "diagnose-postiz-webhook"])
        self.assertTrue((ROOT / "skills" / base["name"] / "scripts" / "campaign_cli.py").is_file())

    def test_marketplaces(self):
        claude = read(".claude-plugin/marketplace.json")
        codex = read(".agents/plugins/marketplace.json")
        self.assertEqual(claude["name"], codex["name"])
        name = read("plugin.json")["name"]
        for market in (claude, codex):
            self.assertEqual([p["name"] for p in market["plugins"]], [name])
        self.assertEqual(claude["plugins"][0]["source"], "./")
        entry = codex["plugins"][0]
        self.assertEqual(entry["source"], {"source": "local", "path": "./"})
        self.assertEqual(entry["policy"]["installation"], "AVAILABLE")

    def test_listing_icon(self):
        ui = read("plugin.json")["extensions"]["com.openai"]["interface"]
        self.assertEqual(ui["logo"], ui["composerIcon"])
        data = (ROOT / ui["logo"]).read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(struct.unpack(">II", data[16:24]), (512, 512))
        self.assertLess(len(data), 2_000_000)
