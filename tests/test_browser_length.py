"""Browser length estimates must match the offline skill and never return copy."""
import html.entities
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
LENGTH = ROOT / "site/length"
CHECK = LENGTH / "check"
sys.path.insert(0, str(LENGTH))
import postiz_bluesky


class BrowserLength(unittest.TestCase):
    def test_reference_names(self):
        names = (CHECK / "names.mjs").read_text().split(chr(96))[1].split()
        self.assertEqual(names, sorted(html.entities.html5))

    @unittest.skipUnless(shutil.which("node"), "requires Node.js 18+ to check the JS module")
    def test_estimates_and_agent_responses(self):
        schedule = json.loads((LENGTH / "schedule.json").read_bytes())
        examples = [p["value"][0]["content"] for p in schedule["posts"]]
        samples = examples + [
            "", " ", "A\x85", "\x85", "<\x85z", "\ufeff", "<\ufeff", "👍🏾", "\ud800", "\udc00",
            "a\u0308", "1 < 2 > 1", "\u00a0", "a\u00a0b", "<p>A&nbsp;B</p>", "A\r\nB",
            "a\nb", "x\tz", "<p></p>", "<p>A &amp; B</p><p>C</p>", "<div>Hi</div>",
            "<p>x</p> <p>y</p>", "</textarea><script>alert(1)</script>", "x&#", "&&#38;",
            "a&unknown;b", "&amp;amp;", "&amp;copy;", "&notebook", "a&copyright=b",
            "https://example.org/?utm_source=x&utm_medium=y", "<p>1 > 0</p>", "<", "<p>👍</p>",
            "a" * 65536, "&" * 65536, "a" * 298 + "🎨", "x" * 299 + "🎵", "x" * 296 + "&",
        ]
        samples.extend("a" + chr(i) + "b" for i in range(128))
        samples.extend("&" + name + "=x" for name in sorted(html.entities.html5))
        samples.extend("x" * i for i in (299, 300, 301))
        script = """
          import {readFileSync} from "node:fs";
          import assert from "node:assert/strict";
          import {measure, lengthTool as tool} from "./count.mjs";
          assert.equal(tool.annotations.readOnlyHint, true);
          assert.equal(tool.inputSchema.additionalProperties, false);
          assert.deepEqual(tool.inputSchema.required, ["content"]);
          for (const bad of [null, 7, {}, [], "x", {content: {}}, {content: "x", ref: "y"}]) {
            assert.deepEqual(await tool.execute(bad), {status: "review", reason: "invalid_input"});
          }
          assert.deepEqual(measure("A".repeat(65537)), {status: "review", reason: "input_too_large"});
          const results = [];
          for (const content of JSON.parse(readFileSync(0, "utf8"))) {
            const report = await tool.execute({content});
            assert.deepEqual(report, measure(content));
            results.push(report);
          }
          process.stdout.write(JSON.stringify(results));
        """
        out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=CHECK,
                             input=json.dumps(samples).encode(), capture_output=True, timeout=15)
        self.assertEqual((out.returncode, out.stderr), (0, b""))
        results = json.loads(out.stdout)
        self.assertEqual(len(results), len(samples))
        for i, (content, result) in enumerate(zip(samples, results)):
            self.assertEqual(result, postiz_bluesky.measure(content), f"case {i}")

    @unittest.skipUnless(shutil.which("node"), "requires Node.js 18+ to check the editor")
    def test_editor_also_works_without_browser_agent_support(self):
        script = """
          import assert from "node:assert/strict";
          import {readFileSync} from "node:fs";
          const posts = JSON.parse(readFileSync("../schedule.json")).posts;
          const events = {}, fields = {};
          const element = id => fields[id] ??= {
            addEventListener(event, cb) { this[event] = cb; }, dataset: {}, focus() {}
          };
          globalThis.window = {addEventListener(name, cb) {events[name] = cb;}};
          globalThis.document = {getElementById: element, querySelector: element};
          const draft = element("draft");
          element("agent").hidden = true;
          for (const mode of ["missing", "rejected", "accepted"]) {
            let registrations = 0, tool, signal;
            if (mode !== "missing") document.modelContext = {
              async registerTool(t, opt) {
                registrations++;
                if (mode === "rejected") throw Error("unsupported");
                tool = t; signal = opt.signal;
              }
            };
            await import("./editor.mjs?" + mode);
            assert.equal(element(".editor").hidden, false);
            assert.equal(element("agent").hidden, mode !== "accepted");
            assert.equal(element("fallback").hidden, true);
            element("sample").click();
            assert.equal(draft.value, posts[0].value[0].content);
            assert.equal(element("verdict").textContent, "1 unit over");
            assert.equal(element("total").textContent, "301");
            element("shorten").click();
            assert.equal(draft.value, posts[2].value[0].content);
            assert.equal(element("verdict").textContent, "At the limit");
            element("clear").click();
            assert.equal(draft.value, "");
            draft.value = "<div>test</div>"; draft.input();
            assert.equal(element("verdict").textContent, "Review needed");
            assert.equal(element("total").textContent, "—");
            draft.value = "unrelated example"; draft.input();
            if (mode === "accepted") {
              assert.equal(tool.name, "check_postiz_bluesky_length");
              const r = await tool.execute({content: "A & B"});
              assert.equal(r.postiz_units, 9);
              assert.equal(r.remaining, 291);
              assert.equal(draft.value, "unrelated example");
              assert.equal(element("total").textContent, "17");
              assert.equal(signal.aborted, false);
            }
            events.pagehide();
            assert.equal(draft.value, "");
            assert.equal(element("total").textContent, "—");
            assert.equal(element("agent").hidden, true);
            if (signal) assert.equal(signal.aborted, true);
            events.pageshow({persisted: true});
            assert.equal(registrations, mode === "missing" ? 0 : 2);
          }
        """
        result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=CHECK,
                                capture_output=True, timeout=10)
        self.assertEqual((result.returncode, result.stderr), (0, b""))
