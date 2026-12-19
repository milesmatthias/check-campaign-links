"""Verify the publishable, dependency-free Agent Skills distribution and examples."""
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import shutil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlparse
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_site
import package

sys.path.insert(0, str(package.SKILL / "scripts"))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


class StaticDiscovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "web"
        self.product = self.path / package.NAME
        build_site.build(self.path)
        self.page = Page()
        self.page.feed((self.product / "index.html").read_text())

    def test_staging_requires_an_empty_destination(self):
        with self.assertRaises(FileExistsError):
            build_site.build(self.path)
        self.assertFalse(any(p.is_symlink() for p in self.path.rglob("*")))

    def test_site_and_path_discovery(self):
        data = package.skill_files()
        roots = [self.product / ".well-known", self.path / ".well-known"]
        for folder in ("skills", "agent-skills"):
            file, twin = (base / folder / "index.json" for base in roots)
            self.assertEqual(file.read_bytes(), twin.read_bytes())
            index = json.loads(file.read_bytes())
            expected = [package.NAME] if folder == "skills" else [
                package.NAME, package.CALENDAR, package.TIMEOUT, package.THREAD, package.LENGTH, package.WEBHOOK
            ]
            self.assertEqual([x["name"] for x in index["skills"]], expected)
            skill = index["skills"][0]
            self.assertEqual(skill["name"], package.NAME)
            self.assertIn("description: " + skill["description"], data["SKILL.md"].decode())
            if folder == "skills":
                self.assertNotIn("$schema", index)
                self.assertCountEqual(skill["files"], data.keys())
                for name in skill["files"]:
                    for base in roots:
                        f = base / folder / skill["name"] / name
                        self.assertEqual(f.read_bytes(), data[name])
                continue
            self.assertEqual(index["$schema"], "https://schemas.agentskills.io/discovery/0.2.0/schema.json")
            self.assertEqual(skill["type"], "archive")
            uri = urlparse(skill["url"])
            self.assertEqual((uri.scheme, uri.netloc), ("https", "softwarebymiles.com"))
            archive = self.path / uri.path.lstrip("/")
            digest = sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(skill["digest"], "sha256:" + digest)
            self.assertIn(digest, archive.name)
            with ZipFile(archive) as z:
                self.assertIn("SKILL.md", z.namelist())
                self.assertCountEqual(z.namelist(), data.keys())
                for part in z.namelist():
                    self.assertEqual(z.read(part), data[part])
                z.extractall(self.path.parent / "demo")
        output = subprocess.check_output(
            [sys.executable, "-B", "-S", "scripts/campaign_cli.py", "demo"],
            cwd=self.path.parent / "demo", timeout=15)
        self.assertIn(b"row02  hold", output)
        self.assertIn(b"C01    observed", output)

    def test_calendar_discovery_is_self_contained(self):
        index = json.loads((self.path / ".well-known/agent-skills/index.json").read_bytes())
        entry = index["skills"][1]
        data = package.calendar_files()
        self.assertIn("description: " + entry["description"], data["SKILL.md"].decode())
        self.assertEqual(entry["type"], "archive")
        url = urlparse(entry["url"])
        self.assertEqual((url.scheme, url.netloc), ("https", "softwarebymiles.com"))
        path = self.path / url.path.lstrip("/")
        digest = sha256(path.read_bytes()).hexdigest()
        self.assertEqual(entry["digest"], "sha256:" + digest)
        self.assertEqual(path.name, package.CALENDAR + "-" + digest + ".zip")
        with ZipFile(path) as z:
            self.assertCountEqual(z.namelist(), data)
            for name in z.namelist():
                self.assertEqual(z.read(name), data[name])

    def test_webhook_skill_needs_only_the_instructions(self):
        listing = json.loads((self.product / ".well-known/agent-skills/index.json").read_bytes())
        entry, = [s for s in listing["skills"] if s["name"] == "diagnose-postiz-webhook"]
        archive = self.path / urlparse(entry["url"]).path.lstrip("/")
        digest = sha256(archive.read_bytes()).hexdigest()
        self.assertEqual(entry["digest"], "sha256:" + digest)
        self.assertEqual(archive.name, package.WEBHOOK + "-" + digest + ".zip")
        with ZipFile(archive) as z:
            self.assertCountEqual(z.namelist(), ["SKILL.md", "LICENSE.txt"])
            self.assertEqual(z.read("LICENSE.txt"), (ROOT / "LICENSE").read_bytes())
            guide = z.read("SKILL.md").decode()
        self.assertEqual(guide, (ROOT / "skills" / package.WEBHOOK / "SKILL.md").read_text())
        self.assertIn("description: " + entry["description"], guide)
        self.assertIn("Hold the retry", guide)
        self.assertIn("unlisted versions unknown", guide)
        self.assertIn("HTTP 204", guide)
        self.assertIn("Discord HTTP 400", guide)
        self.assertIn("most recently updated", guide)
        data = json.loads((self.product / "postiz-webhook/postiz-webhook.json").read_bytes())
        groups = ["internal_only", "channel_fallback", "internal_if_missing"]
        rows = re.findall(r"^- \*\*([\d., ]+)\*\*\.", guide, re.M)
        self.assertEqual(len(rows), len(groups))
        for group, row in zip(groups, rows):
            expected = [key for key, release in data["releases"].items() if release["group"] == group]
            self.assertCountEqual(row.split(", "), expected)
        self.assertEqual(set(groups), {s["group"] for s in data["releases"].values()})
        self.assertEqual(re.findall(r"\d+\.\d+\.\d+", guide),
                         [v for row in rows for v in row.split(", ")])

    def test_timeout_guide_can_be_used_with_only_markdown(self):
        listing = json.loads((self.path / ".well-known/agent-skills/index.json").read_bytes())
        entry = listing["skills"][2]
        folder = self.path / urlparse(entry["url"]).path.lstrip("/")
        digest = sha256(folder.read_bytes()).hexdigest()
        self.assertEqual(entry["digest"], "sha256:" + digest)
        self.assertEqual(folder.name, package.TIMEOUT + "-" + digest + ".zip")
        with ZipFile(folder) as z:
            self.assertCountEqual(z.namelist(), ["SKILL.md", "LICENSE.txt", "check_timeout.py"])
            self.assertEqual(z.read("check_timeout.py"), (ROOT / "skills" / package.TIMEOUT / "check_timeout.py").read_bytes())
            self.assertIn("With only these instructions", z.read("SKILL.md").decode())
            self.assertEqual(z.read("LICENSE.txt"), (ROOT / "LICENSE").read_bytes())
            self.assertEqual(z.read("SKILL.md"), (ROOT / "skills" / package.TIMEOUT / "SKILL.md").read_bytes())
            self.assertIn("description: " + entry["description"], z.read("SKILL.md").decode())

    def test_thread_checker_index_and_separate_inputs(self):
        index = json.loads((self.path / ".well-known/agent-skills/index.json").read_bytes())
        entry = index["skills"][3]
        archive = self.path / urlparse(entry["url"]).path.lstrip("/")
        self.assertEqual(entry["name"], package.THREAD)
        self.assertEqual(entry["digest"], "sha256:" + sha256(archive.read_bytes()).hexdigest())
        path = self.product / "bluesky-thread"
        script = path / "verify_thread.py"
        self.assertEqual((path / "verify_thread.py.sha256").read_text().split(),
                         [sha256(script.read_bytes()).hexdigest(), script.name])
        with ZipFile(archive) as z:
            self.assertCountEqual(z.namelist(), ["verify_thread.py", "LICENSE.txt", "SKILL.md"])
            self.assertEqual(z.read(script.name), script.read_bytes())
            self.assertIn("description: " + entry["description"], z.read("SKILL.md").decode())
        example = json.loads((path / "thread.json").read_bytes())
        for key, file in (("plan", "plan"), ("receipts", "receipts"), ("response", "readback")):
            self.assertEqual(example[key], json.loads((path / (file + ".json")).read_bytes()))
        cli = subprocess.run([sys.executable, "-IBS", str(script), "--strict", "--observed-at",
                              example["observed_at"], "--plan", "plan.json", "--receipts", "receipts.json"],
                             cwd=path, input=(path / "readback.json").read_bytes(), capture_output=True, timeout=7)
        self.assertEqual((cli.returncode, cli.stderr), (1, b""))
        self.assertEqual(json.loads(cli.stdout), json.loads((path / "thread-result.json").read_bytes()))

    def test_page_links_and_privacy(self):
        ids = [attrs["id"] for tag, attrs in self.page.tags if "id" in attrs]
        self.assertEqual(len(ids), len(set(ids)))
        for tag, attrs in self.page.tags:
            self.assertNotIn(tag, {"iframe", "form", "input", "object", "embed", "base", "img"})
            if "aria-controls" in attrs:
                self.assertIn(attrs["aria-controls"], ids)
            for loc in ("src", "href"):
                if loc not in attrs:
                    continue
                value = attrs[loc]
                url = urlparse(value)
                if url.netloc:
                    self.assertEqual(loc, "href")
                    self.assertEqual(url.scheme, "https")
                    if url.netloc == "help.openai.com":
                        self.assertEqual(tag, "a")
                        self.assertEqual(value, "https://help.openai.com/en/articles/20001256-plugins-in-chatgpt")
                    else:
                        self.assertIn(url.netloc, {"github.com", "softwarebymiles.com"})
                    if "/blob/main/" in value:
                        self.assertTrue((ROOT / url.path.split("/blob/main/")[1]).is_file())
                elif value.startswith("#"):
                    self.assertIn(url.fragment, ids)
                elif value != "/":
                    item = self.product / value
                    self.assertTrue((item / "index.html" if value.endswith("/") else item).is_file())
        app, = [json.loads(t) for t in self.page.text if '"@context"' in t]
        server = json.loads((self.product / "server.json").read_bytes())
        self.assertEqual(app["softwareVersion"], server["version"])
        self.assertEqual(app["url"], build_site.ORIGIN + "/" + package.NAME + "/")
        script = (self.product / "examples.js").read_text()
        for word in ("fetch(", "sendBeacon", "XMLHttpRequest", "localStorage", "cookie", "WebSocket"):
            self.assertNotIn(word, script)
        self.assertIn("default-src 'none'", (self.path / "_headers").read_text())

    def test_browser_lookups_load_only_fixed_public_data(self):
        self.assertIn(("script", {"type": "module", "src": "postiz-tools.mjs"}), self.page.tags)
        script = (self.product / "postiz-tools.mjs").read_text()
        modules = build_site.reference_modules(build_site.public_file)
        self.assertEqual(set(modules), {"postiz-alt-text/release-data.mjs", "postiz-webhook/release-data.mjs"})
        self.assertEqual(re.findall(r'import\("\./([^"]+)"\)', script), list(modules))
        self.assertEqual(script.count("import("), 2)
        for name, data in modules.items():
            self.assertEqual((self.product / name).read_bytes(), data)
            self.assertIn("/check-campaign-links/" + name + "\n  Content-Type: text/javascript",
                          (self.path / "_headers").read_text())
        for word in ("fetch(", "sendBeacon", "XMLHttpRequest", "WebSocket", "console.", "cookie",
                     "localStorage", "sessionStorage", "indexedDB", "location.", "exposedTo", "innerHTML"):
            self.assertNotIn(word, script)
        for example in ("lookup_postiz_alt_text", "explain_postiz_webhook"):
            self.assertIn(example, (ROOT / "docs/agents.md").read_text())
        self.assertIn("WebMCP", (ROOT / "PRIVACY.md").read_text())
        self.assertIn("post is too long", (self.product / "postiz-bluesky-length/check/count.mjs").read_text())
        self.assertIn("Postiz Bluesky length", (self.product / "postiz-bluesky-length/check/count.mjs").read_text())

    @unittest.skipUnless(shutil.which("node"), "requires Node.js for browser examples")
    def test_agent_guide_examples_work_as_printed(self):
        text = (self.product / "llms.txt").read_text()
        section = text.split("## WebMCP\n", 1)[1].split("\n## ", 1)[0]
        calls = re.findall(r"`([a-z_]+)` · `(\{[^\n`]+\})`", section)
        self.assertEqual([name for name, _ in calls], [
            "explain_postiz_webhook", "lookup_postiz_alt_text", "check_postiz_bluesky_length"])
        self.assertIn("Use fictional text only with a relay", section)
        self.assertIn("has_post_token:false", section)
        script = """
            import {readFileSync} from 'node:fs';
            import {tools} from './postiz-tools.mjs';
            import {lengthTool} from './postiz-bluesky-length/check/count.mjs';
            const results = [];
            for (const [name, input] of JSON.parse(readFileSync(0, 'utf8'))) {
                const tool = [...tools, lengthTool].find(t => t.name === name);
                results.push(await tool.execute(JSON.parse(input)));
            }
            process.stdout.write(JSON.stringify(results));
        """
        out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=self.product,
                             input=json.dumps(calls), text=True, capture_output=True, timeout=10)
        self.assertEqual(out.returncode, 0, out.stderr)
        webhook, image, draft = json.loads(out.stdout)
        self.assertEqual(webhook["status"], "channel_lookup_on_miss")
        self.assertFalse(webhook["retry_authorized"])
        self.assertEqual(image["length"], "truncated")
        self.assertEqual(draft["postiz_units"], 9)

    def test_agent_guide_answers_and_local_examples(self):
        data = (self.product / "llms.txt").read_bytes()
        self.assertLess(len(data), 6800)
        guide = data.decode()
        self.assertTrue(guide.startswith("# Check Campaign Links\n\n> "))
        for answer in ("2.23.0", "2.24.0", "releaseId", "Hold the retry", "301",
                       "check-postiz-bluesky-length", "data.publicaly_available_post_id",
                       "500 UTF-16 units", "Slack sends an empty field", "off remote docs services"):
            self.assertIn(answer, guide)
        timeout = self.product / "postiz-timeout"
        duplicate = self.product / "postiz-duplicates"
        full = duplicate / "audit_calendar.py"
        single = ROOT / "skills" / package.CALENDAR / "scan_queue.py"
        tasks = [
            (timeout / "check_timeout.py", "--attempt attempt.json", timeout / "list.json", "postiz_attempt"),
            (single, "", duplicate / "queue.json", "postiz_scan"),
            (full, "--scan --candidate draft.json", duplicate / "queue.json", "postiz_candidate"),
        ]
        work = self.path.parent
        (work / "attempt.json").write_bytes((timeout / "attempt.json").read_bytes())
        (work / "draft.json").write_bytes((duplicate / "candidate.json").read_bytes())
        for script, options, listing, check in tasks:
            with self.subTest(check=check):
                flags = [*options.split(), "--strict"]
                shown = " ".join(["python3", "-I", "-B", "-S", script.name, *flags])
                self.assertIn(f"`{shown} < list.json`", guide)
                result = subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *flags],
                                        input=listing.read_bytes(), cwd=work, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 1, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["check"], check)
                self.assertIs(report["retry_authorized"], False)
        example = json.loads((timeout / "agent-input.json").read_bytes())
        self.assertEqual(set(example), {"attempt", "output"})
        self.assertIn("postiz-timeout/agent-input.json)", guide)

    def test_calendar_day_kit(self):
        folder = self.product / "postiz-calendar"
        items = {"index.html", "calendar.css", "calendar.mjs", "index.md", "cases.json", "postiz-day.mjs"}
        self.assertEqual({p.name for p in folder.iterdir()}, items | {"sha256.txt", "postiz-calendar.zip"})
        for name in items:
            self.assertEqual((folder / name).read_bytes(), (ROOT / "site/calendar" / name).read_bytes())
        for name in ("calendar.mjs", "postiz-day.mjs"):
            source = (folder / name).read_text()
            for token in ("fetch(", "sendBeacon", "XMLHttpRequest", "localStorage", "sessionStorage",
                          "document.cookie", "innerHTML", "eval(", "WebSocket", "window.location"):
                self.assertNotIn(token, source)
        editor = (folder / "calendar.mjs").read_text()
        self.assertIn('name:"plan_postiz_day"', editor)
        self.assertIn('annotations:{readOnlyHint:true}', editor)
        self.assertIn('async execute(input) { return planPostizDay(input); }', editor)
        hashes = {name: digest for digest, name in (line.split("  ") for line in
                  (folder / "sha256.txt").read_text().splitlines())}
        self.assertEqual(set(hashes), {"index.md", "cases.json", "postiz-day.mjs", "postiz-calendar.zip"})
        for name, digest in hashes.items():
            self.assertEqual(sha256((folder / name).read_bytes()).hexdigest(), digest)
        with ZipFile(folder / "postiz-calendar.zip") as bundle:
            self.assertCountEqual(bundle.namelist(), ["index.md", "postiz-day.mjs", "cases.json", "LICENSE"])
            for member in bundle.namelist():
                disk = ROOT / member if member == "LICENSE" else folder / member
                self.assertEqual(bundle.read(member), disk.read_bytes())
        self.assertIn('href="postiz-calendar/"', (self.product / "index.html").read_text())

    def test_markdown_discovery_and_example_links(self):
        origin = build_site.ORIGIN
        root = (self.path / "llms.txt").read_text()
        guide = (self.product / "llms.txt").read_text()
        self.assertTrue(root.startswith("# Software by Miles\n\n> "))
        self.assertIn(f"({origin}/.well-known/agent-skills/index.json)", root)
        headers = (self.path / "_headers").read_text()
        sources = [root, guide]
        for part in ("", "postiz-empty-reply/", "bluesky-retry/", "postiz-duplicates/", "postiz-timeout/", "bluesky-thread/", "postiz-alt-text/", "tiktok-post-id/", "postiz-bluesky-length/", "postiz-bluesky-length/check/", "postiz-webhook/", "postiz-connector/", "postiz-calendar/"):
            folder = self.product / part
            page = Page()
            page.feed((folder / "index.html").read_text())
            links = [v for t, v in page.tags if t == "link"]
            self.assertTrue(any(v.get("type") == "text/markdown" and v.get("href") == "index.md"
                                and v.get("rel") == "alternate" for v in links))
            by, = [v["href"] for v in links if v.get("rel") == "describedby"]
            self.assertEqual((folder / by).resolve(), (self.product / "llms.txt").resolve())
            path = "/" + package.NAME + "/" + part + "index.md"
            for index in root, guide:
                self.assertIn(f"({origin}{path})", index)
            self.assertIn(f"\n{path}\n  Content-Type: text/markdown", headers)
            self.assertIn(f'Link: <{path}>; rel="alternate"; type="text/markdown"', headers)
            body = (folder / "index.md").read_text()
            self.assertTrue(body.startswith("# "))
            self.assertLess(len(body.encode("utf-8")), 4000)
            sources.append(body)
            for sample in folder.glob("*.json"):
                if sample.name != "server.json":
                    self.assertIn(f"({origin}/{package.NAME}/{part}{sample.name})", body)
        for src in sources:
            for url in re.findall(r"\]\(([^)]+)\)", src):
                target = urlparse(url)
                self.assertEqual(target.scheme, "https")
                allowed = {"softwarebymiles.com", "github.com"}
                if src == (self.product / "tiktok-post-id" / "index.md").read_text():
                    allowed.update({"developers.tiktok.com", "developer.mozilla.org"})
                if src == (self.product / "postiz-webhook" / "index.md").read_text():
                    allowed.add("docs.discord.com")
                if src == (self.product / "postiz-calendar" / "index.md").read_text():
                    allowed.update({"www.iana.org", "docs.postiz.com"})
                self.assertIn(target.hostname, allowed)
                if target.hostname == "softwarebymiles.com" and target.path != "/":
                    local = self.path / target.path.lstrip("/")
                    self.assertTrue(local.resolve().is_relative_to(self.path.resolve()))
                    if target.path.endswith("/"):
                        local /= "index.html"
                    self.assertTrue(local.is_file(), url)

    def test_bluesky_length_skill_can_run_without_checkout(self):
        index = json.loads((self.path / ".well-known/agent-skills/index.json").read_bytes())
        entry, = [row for row in index["skills"] if row["name"] == "check-postiz-bluesky-length"]
        self.assertEqual(entry["type"], "archive")
        uri = urlparse(entry["url"])
        self.assertEqual((uri.scheme, uri.netloc), ("https", "softwarebymiles.com"))
        archive = self.path / uri.path.lstrip("/")
        digest = sha256(archive.read_bytes()).hexdigest()
        self.assertEqual(entry["digest"], "sha256:" + digest)
        self.assertEqual(archive, self.product / "skills" / (entry["name"] + "-" + digest + ".zip"))
        demo = self.product / "postiz-bluesky-length"
        with ZipFile(archive) as z, TemporaryDirectory() as tmp:
            self.assertCountEqual(z.namelist(), ["SKILL.md", "postiz_bluesky.py", "LICENSE.txt"])
            self.assertEqual(z.read("LICENSE.txt"), (ROOT / "LICENSE").read_bytes())
            self.assertEqual(z.read("postiz_bluesky.py"), (demo / "postiz_bluesky.py").read_bytes())
            guide = z.read("SKILL.md").decode()
            self.assertIn("name: " + entry["name"] + "\n", guide)
            self.assertIn("description: " + entry["description"] + "\n", guide)
            self.assertIn("post is too long, please fix it", entry["description"])
            z.extractall(tmp)
            proc = subprocess.run([sys.executable, "-I", "-B", "-S", "postiz_bluesky.py"],
                                  cwd=tmp, input=(demo / "schedule.json").read_bytes(),
                                  capture_output=True, timeout=10)
            self.assertEqual((proc.returncode, proc.stderr), (1, b""))
            self.assertEqual(json.loads(proc.stdout), json.loads((demo / "result.json").read_bytes()))
            self.assertCountEqual([p.name for p in Path(tmp).iterdir()], z.namelist())

    def test_bluesky_length_download_and_result(self):
        root = self.product / "postiz-bluesky-length"
        files = {name: digest for digest, name in
                 (line.split() for line in (root / "sha256.txt").read_text().splitlines())}
        self.assertEqual(set(files), {"postiz_bluesky.py", "schedule.json", "result.json"})
        for name, digest in files.items():
            data = (root / name).read_bytes()
            self.assertEqual(sha256(data).hexdigest(), digest)
            self.assertEqual((ROOT / "site" / "length" / name).read_bytes(), data)
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", "postiz_bluesky.py"],
                              input=(root / "schedule.json").read_bytes(), cwd=root,
                              capture_output=True, timeout=7)
        self.assertEqual((proc.returncode, proc.stderr), (1, b""))
        self.assertEqual(json.loads(proc.stdout), json.loads((root / "result.json").read_bytes()))
        view = Page()
        view.feed((root / "index.html").read_text())
        articles = [attrs["id"] for tag, attrs in view.tags if tag == "article"]
        switches = [attrs["aria-controls"] for _, attrs in view.tags if "aria-controls" in attrs]
        self.assertEqual(articles, ["plain", "paragraph", "edited"])
        self.assertEqual(switches, articles)
        self.assertEqual([v.get("src") for t, v in view.tags if t == "script"], ["../examples.js"])
        for t, attrs in view.tags:
            self.assertNotIn(t, {"iframe", "form", "input", "textarea", "object", "embed", "base"})
            if t == "a" and not attrs["href"].startswith("https://"):
                target = urlparse(attrs["href"])
                link = root / target.path
                self.assertTrue(link.exists(), target.path)
                if target.fragment:
                    doc = (link / "index.html" if link.is_dir() else link).read_text()
                    self.assertIn(f'id="{target.fragment}"', doc)

    def test_browser_counter_is_local_and_separate_from_the_examples(self):
        root = self.product / "postiz-bluesky-length/check"
        self.assertEqual({p.name for p in root.iterdir()},
                         {"index.html", "index.md", "check.css", "editor.mjs", "count.mjs", "names.mjs"})
        page = Page()
        page.feed((root / "index.html").read_text())
        box, = [attrs for tag, attrs in page.tags if tag == "textarea"]
        self.assertEqual(box["id"], "draft")
        self.assertEqual(box["spellcheck"], "false")
        self.assertEqual(box["autocomplete"], "off")
        for key in ("name", "form", "maxlength"):
            self.assertNotIn(key, box)
        self.assertIn(("script", {"type": "module", "src": "editor.mjs"}), page.tags)
        for t, attrs in page.tags:
            self.assertNotIn(t, {"iframe", "form", "input", "object", "embed", "base", "img"})
            self.assertFalse(any(k.startswith("on") for k in attrs))
            for key in ("src", "href"):
                if key not in attrs:
                    continue
                url = urlparse(attrs[key])
                if not url.scheme:
                    link = root / url.path
                    self.assertTrue(link.exists())
                    if url.fragment:
                        doc = (link / "index.html" if link.is_dir() else link).read_text()
                        self.assertIn(f'id="{url.fragment}"', doc)
                else:
                    self.assertIn(t, ("a", "link"))
                    self.assertEqual(url.scheme, "https")
                    self.assertIn(url.hostname, {"github.com", "softwarebymiles.com"})
        for name in ("count.mjs", "editor.mjs", "names.mjs"):
            data = (root / name).read_text()
            for token in ("fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "localStorage",
                          "sessionStorage", "indexedDB", "document.cookie", "innerHTML", "outerHTML",
                          "insertAdjacentHTML", "location.", "console.", "eval(", "exposedTo"):
                self.assertNotIn(token, data)
        self.assertNotIn("document.", (root / "count.mjs").read_text())
        self.assertIn('href="check/"', (root.parent / "index.html").read_text())
        self.assertIn('id="offline"', (root.parent / "index.html").read_text())
        self.assertIn('href="postiz-bluesky-length/check/"', (self.product / "index.html").read_text())
        self.assertIn("check_postiz_bluesky_length", (root / "index.md").read_text())
        self.assertIn("browser counter", (ROOT / "PRIVACY.md").read_text())

    def test_tiktok_download_and_status_examples(self):
        root = self.product / "tiktok-post-id"
        suite = json.loads((root / "cases.json").read_text())
        self.assertEqual(len({c["name"] for c in suite["cases"]}), 19)
        self.assertEqual(suite["version"], 1)
        page = (root / "index.html").read_text()
        first = suite["cases"][0]
        ids = first["expect"]["ids"]
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual(len(set(map(float, ids))), 1)
        for exact in ids:
            self.assertIn(exact, re.sub(r"</?mark>", "", page))
        for case in suite["cases"]:
            data = json.loads(case["body"])["data"]
            if case["expect"] is not None:
                self.assertEqual(case["expect"]["status"], data["status"])
                self.assertEqual(case["expect"]["ids"], [str(n) for n in data.get("publicaly_available_post_id", [])])
        names = {"read-status.mjs", "read-status.test.mjs", "cases.json", "index.md"}
        zipname = "tiktok-post-id-tests.zip"
        with ZipFile(root / zipname) as archive:
            self.assertCountEqual(archive.namelist(), names | {"LICENSE"})
            self.assertEqual(archive.read("LICENSE"), (ROOT / "LICENSE").read_bytes())
            for name in names:
                self.assertEqual(archive.read(name), (root / name).read_bytes())
        self.assertCountEqual((root / "sha256.txt").read_text().splitlines(), [
            sha256((root / name).read_bytes()).hexdigest() + "  " + name for name in names | {zipname}
        ])
        for name in ("read-status.mjs", "read-status.test.mjs", "example.js"):
            script = (root / name).read_text()
            for word in ("fetch(", "sendBeacon", "XMLHttpRequest", "localStorage", "cookie", "WebSocket"):
                self.assertNotIn(word, script)

    def test_one_file_scan_and_release_match(self):
        folder = self.product / "postiz-duplicates"
        script = folder / "audit_calendar.py"
        self.assertEqual(script.read_bytes(), package.calendar_files()["audit_calendar.py"])
        self.assertEqual((folder / "audit_calendar.py.sha256").read_text(),
                         sha256(script.read_bytes()).hexdigest() + "  audit_calendar.py\n")
        result = subprocess.run([sys.executable, "-IBS", str(script), "--scan", "--strict"],
                                input=(folder / "queue.json").read_bytes(), capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, b"")
        data = json.loads(result.stdout)
        self.assertEqual(data, json.loads((folder / "scan-result.json").read_bytes()))
        tool = (folder / "postiz-tool.json").read_bytes()
        self.assertEqual(tool, (package.SKILL / "references/postiz-tool.json").read_bytes())
        handoff = subprocess.run([sys.executable, "-IBS", str(script), "--scan", "--postiz-tool", "--strict"],
                                 input=tool, capture_output=True, timeout=10)
        self.assertEqual((handoff.returncode, handoff.stderr), (1,b""))
        direct = json.loads(handoff.stdout)
        self.assertEqual(direct["groups"], data["groups"])
        self.assertEqual(direct["state_counts"], data["state_counts"])
        self.assertEqual(data["queued_ids_to_review"], ["A1", "A2", "A3"])
        self.assertFalse(data["approvals_checked"] or data["retry_authorized"])
        self.assertIn('Content-Disposition: attachment; filename="audit_calendar.py"', (self.path / "_headers").read_text())

    def test_proposed_post_example_and_sitemap(self):
        import xml.etree.ElementTree as ET
        folder = self.product / "postiz-duplicates"
        self.assertEqual((folder / "candidate.json").read_bytes(), (ROOT / "examples/candidate.json").read_bytes())
        args = json.loads((folder / "preflight.json").read_bytes())
        self.assertEqual(args["candidate"], json.loads((folder / "candidate.json").read_bytes()))
        self.assertEqual(args["output"], json.loads((folder / "postiz-tool.json").read_bytes())["output"])
        result = json.loads((folder / "preflight-result.json").read_bytes())
        self.assertEqual(result["warnings"], {"repeat_queued_before": ["A1", "A2"]})
        self.assertFalse(result["range_verified"] or result["delivery_verified"] or result["retry_authorized"])
        links = [entry.text for entry in ET.parse(self.product / "sitemap.xml").iterfind(".//{*}loc")]
        self.assertCountEqual(links, [f"{build_site.ORIGIN}/{package.NAME}/{slug}"
                                     for slug in ("", "postiz-duplicates/", "bluesky-retry/",
                                                  "postiz-empty-reply/", "postiz-timeout/", "bluesky-thread/", "postiz-alt-text/", "tiktok-post-id/", "postiz-bluesky-length/", "postiz-bluesky-length/check/", "postiz-webhook/", "postiz-connector/", "postiz-calendar/")])
        self.assertIn('href="sitemap.xml"',(self.product / "index.html").read_text())

    def test_one_download_reproduces_both_timeout_examples(self):
        folder = self.product / "postiz-timeout"
        for key in ("postiz-timeout.zip", "check_timeout.py"):
            data = (folder / key).read_bytes()
            self.assertEqual((folder / (key + ".sha256")).read_text(),
                             sha256(data).hexdigest() + "  " + key + "\n")
            for page in ("index.html", "index.md"):
                self.assertIn(key, (folder / page).read_text())
        with ZipFile(folder / "postiz-timeout.zip") as z, TemporaryDirectory() as directory:
            expected = ["SKILL.md", "LICENSE.txt", "README.md", "check_timeout.py", "attempt.json",
                        "list.json", "result.json", "agent-input.json", "agent-result.json", "tool-list.json"]
            self.assertCountEqual(z.namelist(), expected)
            self.assertEqual(z.read("check_timeout.py"), (folder / "check_timeout.py").read_bytes())
            self.assertEqual(json.loads(z.read("tool-list.json")), json.loads(z.read("agent-input.json"))["output"])
            self.assertEqual(z.read("LICENSE.txt"), (ROOT / "LICENSE").read_bytes())
            z.extractall(directory)
            for inp, flags, report in [("list.json", [], "result.json"),
                                       ("tool-list.json", ["--postiz-tool"], "agent-result.json")]:
                cmd = ["check_timeout.py", "--attempt", "attempt.json", *flags, "--strict"]
                self.assertIn(" ".join(cmd) + " < " + inp, z.read("README.md").decode())
                reply = subprocess.run([sys.executable, "-IBS", *cmd], input=z.read(inp), cwd=directory,
                                       capture_output=True, timeout=8)
                self.assertEqual((reply.returncode, reply.stderr), (1, b""))
                self.assertEqual(json.loads(reply.stdout), json.loads(z.read(report)))
                self.assertEqual(z.read(report), (folder / report).read_bytes())
            self.assertCountEqual([f.name for f in Path(directory).iterdir()], expected)

    def test_timeout_examples_explain_why_the_error_needs_a_provider_check(self):
        folder = self.product / "postiz-timeout"
        args = json.loads((folder / "agent-input.json").read_bytes())
        self.assertEqual(args["attempt"], json.loads((folder / "attempt.json").read_bytes()))
        self.assertNotIn("releaseURL", args["output"]["posts"][2])
        for file, reference in (("result.json", True), ("agent-result.json", False)):
            r = json.loads((folder / file).read_bytes())
            self.assertEqual(r["decision"], "hold_retry")
            self.assertFalse(r["retry_authorized"] or r["attempt_confirmed"] or r["delivery_verified"])
            self.assertEqual([t["possible_rows"] for t in r["targets"]], [1, 1, 1, 2, 0])
            flags = r["targets"][2]["records"][0]["flags"]
            self.assertIn("provider_error", flags)
            self.assertEqual("publication_reference" in flags, reference)
            self.assertNotIn("example.org", json.dumps(r))

    def test_connector_version_sources_and_saved_result(self):
        folder = self.product / "postiz-connector"
        table = json.loads((folder / "versions.json").read_bytes())
        docs = (ROOT / "docs/postiz-versions.md").read_text()
        self.assertIn(table["relay"], docs)
        self.assertEqual(len(table["versions"]), 18)
        active = []
        from queue_scan import POSTIZ_VERSIONS, NO_ERROR_FIELD, NO_NOTE_FIELD
        for tag, item in table["versions"].items():
            for link in (item["registration"], item["integrationList"]["source"]):
                self.assertIn(link, docs)
            posts = item["postsListTool"]
            if not posts["registered"]:
                self.assertNotIn(tag, POSTIZ_VERSIONS)
                continue
            active.append(tag)
            self.assertIn(posts["source"], docs)
            absent = {"error"} if tag in NO_ERROR_FIELD else set()
            if tag in NO_NOTE_FIELD:
                absent.update(("note", "integrationPicture"))
            self.assertEqual(set(posts["missing"]), absent)
            self.assertEqual(item["integrationList"]["missing"], ["reconnectSuggested"] if absent else [])
        self.assertEqual(tuple(active), POSTIZ_VERSIONS)
        data = (folder / "postiz-2-26-2.json").read_bytes()
        args = json.loads((folder / "arguments.json").read_bytes())
        self.assertEqual(args, {**json.loads(data), "postiz_version": "2.26.2"})
        result = json.loads((folder / "result.json").read_bytes())
        from offline_mcp import execute
        self.assertEqual(execute("scan_postiz_queue", args, None)["structuredContent"], result)
        self.assertEqual(result["state_counts"]["PUBLISHED"], 1)
        self.assertEqual(result["version_source"], "caller_declared")
        self.assertFalse(result["retry_authorized"] or result["delivery_verified"])
        self.assertNotIn("Winter route", json.dumps(result))
        script = self.product / "postiz-duplicates" / "audit_calendar.py"
        invocation = "audit_calendar.py --scan --postiz-tool --postiz-version 2.26.2 --strict"
        for name in ("index.md", "index.html"):
            self.assertIn(invocation, (folder / name).read_text())
        run = subprocess.run([sys.executable, "-I", "-B", "-S", script, *invocation.split()[1:]],
                             input=data, capture_output=True, timeout=10)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stdout), result)

    def test_answer_pages_and_replays(self):
        base = self.product / "postiz-empty-reply"
        for folder in (base, self.product / "bluesky-retry", self.product / "postiz-duplicates",
                       self.product / "postiz-timeout", self.product / "postiz-connector", self.product / "bluesky-thread"):
            page = Page()
            page.feed((folder / "index.html").read_text())
            for tag, attrs in page.tags:
                self.assertNotIn(tag, {"iframe", "form", "script", "input"})
                link = attrs.get("href")
                if not link or link == "/" or link.startswith("https://"):
                    continue
                dest = folder / link
                self.assertTrue(dest.resolve().is_relative_to(self.product.resolve()))
                self.assertTrue((dest / "index.html" if link.endswith("/") else dest).is_file())
            self.assertTrue(any(a.get("href") == folder.name + "/" for t, a in self.page.tags if t == "a"))
        before = json.loads((base / "empty-reply.json").read_bytes())
        after = json.loads((base / "restored-reply.json").read_bytes())
        self.assertEqual(before["approved"], after["approved"])
        self.assertEqual(before["response"], after["previous"]["response"])
        held = json.loads((base / "empty-reply-result.json").read_bytes())
        self.assertEqual(held["ids_by_decision"]["hold"], ["intro", "reply"])
        self.assertEqual(held["exceptions"]["expected_url_absent"], ["reply"])
        fixed = json.loads((base / "restored-reply-result.json").read_bytes())
        self.assertEqual(fixed["recheck"]["changes"]["no_longer_flagged"], ["intro", "reply"])
        self.assertEqual(fixed["ids_by_decision"]["match"], ["intro", "reply"])
        data = json.loads((self.product / "bluesky-retry/bluesky-records.json").read_bytes())
        record = data["response"]["posts"][1]["record"]
        facet, = record["facets"]
        index = facet["index"]
        self.assertEqual(record["text"].encode()[index["byteStart"]:index["byteEnd"]], b"Read the news")
        self.assertTrue(facet["features"][0]["uri"].endswith("utm_campaign=fall"))
        bsky = json.loads((self.product / "bluesky-retry/bluesky-records-result.json").read_bytes())
        self.assertEqual(bsky["ids_by_result"], {"observed":["C01"], "different":["C02"], "unresolved":["C03"]})

    def test_claims_match_the_fictional_workflows(self):
        calendar = json.loads(subprocess.check_output([
            sys.executable, "-B", "examples/audit_calendar.py", "examples/approved.csv",
            "--as-of", "2026-12-17T18:15:00Z"], input=(ROOT / "examples/postiz-list.json").read_bytes(),
            cwd=ROOT, timeout=15))
        self.assertEqual(calendar["exceptions"]["expected_url_absent"], ["P01"])
        self.assertEqual(calendar["exceptions"]["changed_link_or_wrapper"], ["P04"])
        self.assertTrue({"P01", "P04"} <= set(calendar["ids_by_decision"]["hold"]))
        records = (package.SKILL / "references/receipts.json").read_bytes()
        delivery = json.loads(subprocess.check_output(
            [sys.executable, "-B", "campaign.py", "receipts"], input=records, cwd=ROOT, timeout=15))
        self.assertIn("C01", delivery["ids_by_result"]["observed"])
        self.assertFalse(delivery["retry_authorized"])
        self.assertIn(("C01", "error"), [(a["id"], a["state"]) for a in json.loads(records)["attempts"]])
        for expected in ("Hold P01.", "Hold P04.", "C01", "Skip the retry.", "utm_campaign=winter"):
            self.assertIn(expected, "".join(self.page.text))
