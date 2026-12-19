"""Rebuild all artifacts and check them from an empty working directory."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package


class Distribution(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.build = self.directory / "artifacts"
        package.build(self.build)

    def test_repeatable_archives_and_manifest(self):
        second = self.directory / "second"
        package.build(second)
        lines = (self.build / "SHA256SUMS").read_text().splitlines()
        self.assertCountEqual([line.split()[1] for line in lines], [
            "check-campaign-links.pyz", "check-campaign-links.zip", "check-campaign-links-plugin.zip",
            "check-campaign-links.mcpb", "server.json", "audit-postiz-queue.zip",
        ])
        for line in lines:
            digest, name = line.split()
            body = (self.build / name).read_bytes()
            self.assertEqual(body, (second / name).read_bytes())
            self.assertEqual(sha256(body).hexdigest(), digest)

    def test_standalone_skill_matches_sources(self):
        expected = {
            p.relative_to(package.SKILL).as_posix(): p.read_bytes()
            for p in package.SKILL.rglob("*")
            if p.is_file() and p.suffix in {".json", ".py", ".md", ".yaml", ".txt"}
            and not p.name.startswith(".")
        }
        with ZipFile(self.build / "check-campaign-links.zip") as archive:
            self.assertIsNone(archive.testzip())
            self.assertCountEqual(archive.namelist(), ["check-campaign-links/" + x for x in expected])
            for name, content in expected.items():
                self.assertEqual(archive.read("check-campaign-links/" + name), content)

    def test_demo_and_examples_without_checkout(self):
        with ZipFile(self.build / "check-campaign-links.zip") as z:
            z.extractall(self.directory)
        skill = self.directory / "check-campaign-links"

        def run(path, *args, fixture=None):
            raw = b"" if fixture is None else (skill / "references" / fixture).read_bytes()
            result = subprocess.run(
                [sys.executable, "-B", str(path), *args], cwd=self.directory, input=raw,
                capture_output=True, timeout=5, check=True,
            )
            self.assertEqual(result.stderr, b"")
            return result.stdout

        program = self.build / "check-campaign-links.pyz"
        tool = skill / "scripts/campaign_cli.py"
        self.assertEqual(run(program, "demo"), run(tool, "demo"))
        for mode in ["queue", "receipts"]:
            fixture = mode + ".json"
            answer = run(program, mode, fixture=fixture)
            self.assertEqual(answer, run(tool, mode, fixture=fixture))
            self.assertFalse(json.loads(answer)["retry_authorized"])
        for name, mode in [("plan", "postiz"), ("saved", "postiz_saved_x"),
                           ("forecast", "opentweet_forecast")]:
            answer = run(skill / "scripts/check.py", "--compact", fixture=name + ".json")
            self.assertEqual(json.loads(answer)["check"], mode)

    def test_documented_isolated_scan_works_in_both_extracted_packages(self):
        for i,(file,subpath) in enumerate((("check-campaign-links.zip","check-campaign-links"),
                                           ("check-campaign-links-plugin.zip","skills/check-campaign-links"))):
            folder = self.directory / str(i)
            with ZipFile(self.build / file) as z:
                z.extractall(folder)
            root = folder / subpath
            example = (root / "references/postiz-tool.json").read_bytes()
            args = [sys.executable, "-I", "-B", "-S", "scripts/campaign_cli.py", "scan", "--strict"]
            run = subprocess.run(args, cwd=root, input=example, timeout=10, capture_output=True)
            self.assertEqual((run.returncode,run.stderr), (1,b""))
            report = json.loads(run.stdout)
            self.assertEqual(report["queued_ids_to_review"], ["A1","A2","A3"])
            self.assertFalse(report["retry_authorized"])
            self.assertFalse(list(root.rglob("__pycache__")))

    def test_a_mirrored_instruction_file_can_point_back_to_the_whole_skill(self):
        # Some catalogs index only files at the top of a skill directory.
        with ZipFile(self.build / "check-campaign-links.zip") as archive:
            prefix = "check-campaign-links/"
            text = archive.read(prefix + "SKILL.md").decode()
            for path in ("scripts/campaign_cli.py", "references/guide.md"):
                self.assertIn(prefix + path, archive.namelist())
                self.assertIn(path, text)
        self.assertIn("https://github.com/milesmatthias/check-campaign-links/releases/latest", text)
        self.assertIn("Do not download or install anything automatically", text)

    def test_calendar_zip_in_an_empty_directory(self):
        with ZipFile(self.build / "audit-postiz-queue.zip") as archive:
            self.assertCountEqual(archive.namelist(), ["audit-postiz-queue/" + k for k in package.calendar_files()])
            archive.extractall(self.directory)
        skill = self.directory / package.CALENDAR
        result = subprocess.check_output([sys.executable, "-I", "-B", "-S", "audit_calendar.py", "--demo"],
                                         cwd=skill, stdin=subprocess.DEVNULL, timeout=10)
        self.assertEqual(json.loads(result)["ids_by_decision"]["hold"], ["P01", "P02", "P04"])

    def test_packaged_task_links_land_on_guide_sections(self):
        with ZipFile(self.build / "check-campaign-links.zip") as archive:
            skill = archive.read("check-campaign-links/SKILL.md").decode()
            guide = archive.read("check-campaign-links/references/guide.md").decode()
        links = re.findall(r"\]\(references/guide\.md#([^)]+)\)", skill)
        self.assertIn("postiz-agent-result", links)
        self.assertIn("duplicate-scheduled-posts", links)
        self.assertIn("postiz-audit", links)
        self.assertIn("bluesky-retry", links)
        self.assertIn("verify-scheduled-posts", links)
        self.assertIn("postiz-links", links)
        headings = [title.lower().replace(" ", "-")
                    for title in re.findall(r"^#{2,3} ([A-Za-z ]+)$", guide, re.M)]
        for target in links:
            self.assertEqual(headings.count(target), 1, target)

    def test_relative_document_links(self):
        files = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *ROOT.glob("docs/*.md"),
                 *package.SKILL.rglob("*.md")]
        for page in files:
            for href in re.findall(r"\]\(([^)\n]+)\)", page.read_text(encoding="utf-8")):
                if href.startswith(("https://", "#")):
                    continue
                linked = (page.parent / href.split("#")[0]).resolve()
                self.assertTrue(linked.is_relative_to(ROOT) and linked.is_file(), (page, href))
                if page.is_relative_to(package.SKILL):
                    self.assertTrue(linked.is_relative_to(package.SKILL), (page, href))


if __name__ == "__main__":
    unittest.main()
