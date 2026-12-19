"""Run the exact browser lookups offline against the published release tables."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SITE = Path(__file__).resolve().parents[1] / "site"
sys.path.insert(0, str(SITE.parent / "tools"))
import build_site


@unittest.skipUnless(shutil.which("node"), "requires Node.js 18+ for module tests")
class BrowserLookups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        version = subprocess.check_output(["node", "--version"]).decode()
        if int(version[1:].split(".")[0]) < 18:
            raise unittest.SkipTest("requires Node.js 18+")
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        shutil.copyfile(SITE / "postiz-tools.mjs", cls.root / "postiz-tools.mjs")
        for path, data in build_site.reference_modules(build_site.public_file).items():
            module = cls.root / path
            module.parent.mkdir(exist_ok=True)
            module.write_bytes(data)
        cls.alt = json.loads((SITE / "alt/coverage.json").read_bytes())
        cls.proof = json.loads((SITE / "alt/sources.json").read_bytes())
        cls.webhook = json.loads((SITE / "webhook/postiz-webhook.json").read_bytes())

    def run_browser(self, calls, root=None):
        script = """
          import {readFileSync} from "node:fs";
          import assert from "node:assert/strict";
          const handlers = {}, offered = [];
          globalThis.window = {addEventListener(name, fn) {handlers[name] = fn;}};
          globalThis.document = {modelContext: {async registerTool(tool, options) {
            offered.push({tool, signal: options.signal});
          }}};
          const {tools} = await import("./postiz-tools.mjs");
          const [alt, hook] = offered.map(x => x.tool);
          assert.deepEqual(tools, [alt, hook]);
          assert.equal(alt.name, "lookup_postiz_alt_text");
          assert.equal(hook.name, "explain_postiz_webhook");
          for (const tool of tools) {
            assert.equal(tool.inputSchema.additionalProperties, false);
            assert.deepEqual(tool.annotations, {readOnlyHint: true});
          }
          const results = [];
          for (const [id, args] of JSON.parse(readFileSync(0, "utf8"))) {
            results.push(await tools[id].execute(args));
          }
          handlers.pagehide();
          assert.ok(offered.every(record => record.signal.aborted));
          handlers.pageshow({persisted:true});
          assert.equal(offered.length, 4);
          assert.equal(offered[2].signal.aborted, false);
          process.stdout.write(JSON.stringify({channels: alt.inputSchema.properties.channel.enum, results}));
        """
        out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=root or self.root,
                             input=json.dumps(calls).encode(), capture_output=True, timeout=10)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn(b"private-fixture", out.stdout)
        data = json.loads(out.stdout)
        self.assertCountEqual(data["channels"], self.alt["channels"])
        self.assertEqual(len(calls), len(data["results"]))
        return data["results"]

    def test_all_channels_versions_limits_and_sources(self):
        calls = [(0, {"channel": channel, "version": version, "has_post_token": False, "alt_units": n})
                 for channel in self.alt["channels"] for version in self.alt["versions"]
                 for n in (500, 501, 1000, 1001)]
        self.assertEqual(len(calls), 520)
        for (_, args), data in zip(calls, self.run_browser(calls)):
            key, v, n = args["channel"], args["version"], args["alt_units"]
            row = self.alt["channels"][key]
            status = row["versions"][v]
            self.assertEqual((data["version"], data["channel"], data["status"]), (v, key, status))
            self.assertEqual(data["rule"], self.alt["rules"][status])
            self.assertEqual(data["scope"], self.alt["scope"])
            release = self.proof["versions"][v]
            main = row.get("shared", key)
            expected = [(main, 0)]
            if main != key:
                expected.append((key, 0))
            if row.get("max_utf16_if_mapped") and status in ("mapped", "capped"):
                cap = row["max_utf16_if_mapped"]
                expected.append((main, 1))
                verdict = "within_source_limit" if n <= cap else (
                    "truncated" if key == "pinterest" else "can_fail_validation")
                self.assertEqual((data["limit_utf16"], data["length"]), (cap, verdict))
            else:
                self.assertNotIn("length", data)
            sources = []
            for provider, idx in expected:
                source = self.proof["files"][release["proof"][provider]]
                a, b = source["lines"][idx]
                sources.append(f"https://github.com/gitroomhq/postiz-app/blob/{release['commit']}/{source['path']}#L{a}-L{b}")
            self.assertEqual(data["sources"], sources)

    def test_webhook_cases_and_pinned_references(self):
        calls = [(1, {"version": "v" + version, "scenario": mode}) for version in self.webhook["releases"]
                 for mode in ("distinct_ids", "missing_provider_id", "test_button")]
        self.assertEqual(len(calls), 54)
        for (_, args), data in zip(calls, self.run_browser(calls)):
            v, case = args["version"][1:], args["scenario"]
            row = self.webhook["releases"][v]
            if case == "test_button":
                expected = "sample_only"
                keys = ("ui_test", "test_endpoint")
            else:
                keys = ("flow_send", "store_lookup")
                if case == "distinct_ids":
                    expected = "empty_array_possible" if row["group"] == "internal_only" else "channel_lookup_on_miss"
                else:
                    expected = "uses_internal_root" if row["group"] == "internal_if_missing" else "missing_id_unresolved"
            self.assertEqual((data["version"], data["scenario"], data["status"]), (v, case, expected))
            self.assertIs(data["retry_authorized"], False)
            self.assertEqual(data["scope"], self.webhook["scope"])
            self.assertEqual(len(data["sources"]), 2)
            for key, url in zip(keys, data["sources"]):
                kind = key.split("_")[0] if key != "flow_send" else row["workflow"]
                a, b = row["lines"][key]
                path = self.webhook["paths"][kind]
                self.assertEqual(url, f"https://github.com/gitroomhq/postiz-app/blob/{row['commit']}/{path}#L{a}-L{b}")

    def test_ambiguous_inputs_and_missing_data_fail_closed(self):
        alt = {"channel": "instagram", "version": "2.30.0"}
        hook = {"version": "2.24.0", "scenario": "distinct_ids"}
        bad = [(i, v) for i in (0, 1) for v in (None, {}, [], False, "private-fixture", {"version": "2.30.0"})]
        for i, valid in enumerate((alt, hook)):
            bad.extend((i, dict(valid, version=v)) for v in ("2.29.0", "2", "main", "__proto__", "private-fixture"))
            bad.append((i, dict(valid, data="private-fixture")))
        bad.extend((0, dict(alt, alt_units=n)) for n in (0, -1, 1.5, False, "501", None))
        bad.extend([(0, dict(alt, version="2.25.2")), (0, dict(alt, version="2.25.2", has_post_token=True)),
                    (0, dict(alt, has_post_token="false")), (0, dict(alt, channel="constructor")),
                    (1, dict(hook, scenario="private-fixture"))])
        for r in self.run_browser(bad):
            self.assertEqual(r["status"], "unknown")
            self.assertNotIn("sources", r)
        valid = [(0, alt), (1, hook)]
        self.assertEqual(self.run_browser(valid)[0]["length"], "unknown")
        with TemporaryDirectory() as tmp:
            shutil.copyfile(self.root / "postiz-tools.mjs", Path(tmp) / "postiz-tools.mjs")
            for result in self.run_browser(valid, tmp):
                self.assertEqual((result["status"], result["reason"]), ("unknown", "reference_unavailable"))
