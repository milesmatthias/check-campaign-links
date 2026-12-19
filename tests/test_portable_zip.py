"""The download for plugin hosts must be self-contained and reproducible."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package
import package_plugin
import build_site


class PortableZip(unittest.TestCase):
    def test_website_matches_source_and_runs_disconnected(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            site = folder / "site"
            build_site.build(site)
            downloadable = site / package.NAME / "check-campaign-links-plugin.zip"
            local = folder / "other.zip"
            digest = package_plugin.build(local)
            release = folder / "release"
            package.build(release)
            self.assertEqual((release / downloadable.name).read_bytes(), downloadable.read_bytes())
            self.assertEqual(local.read_bytes(), downloadable.read_bytes())
            self.assertEqual(digest, sha256(downloadable.read_bytes()).hexdigest())
            expected = (site / package.NAME / "plugin-sha256.txt").read_text().split()
            self.assertEqual(expected, [digest, downloadable.name])
            prefix = "skills/" + package.NAME + "/"
            with ZipFile(downloadable) as archive:
                content = package.skill_files()
                calendar = {"skills/" + package.CALENDAR + "/" + k: v for k, v in package.calendar_files().items()}
                timeout = {"skills/" + package.TIMEOUT + "/" + k: v for k, v in package.timeout_files().items()}
                threads = {"skills/" + package.THREAD + "/" + k: v for k, v in package.thread_files().items()}
                length = {"skills/" + package.LENGTH + "/" + k: v for k, v in package.length_files().items()}
                webhook = {"skills/" + package.WEBHOOK + "/" + k: v for k, v in package.guide_files(package.WEBHOOK).items()}
                other = {**calendar, **timeout, **threads, **length, **webhook}
                self.assertCountEqual(archive.namelist(), [prefix + k for k in content] + list(other) + [
                    "plugin.json", "LICENSE", "SUPPORT.md", "PRIVACY.md", "assets/icon.png"])
                for name, body in content.items():
                    self.assertEqual(archive.read(prefix + name), body)
                for name, body in other.items():
                    self.assertEqual(archive.read(name), body)
                manifest = json.loads(archive.read("plugin.json"))
                self.assertFalse(set(manifest) & {"mcpServers", "hooks", "agents", "commands"})
                self.assertEqual(manifest["name"], package.NAME)
                info = manifest["extensions"]["com.openai"]["interface"]
                self.assertEqual(info["websiteURL"], build_site.ORIGIN + "/" + package.NAME + "/")
                for key in ("privacyPolicyURL", "supportURL"):
                    self.assertTrue(info[key].startswith(manifest["repository"] + "/blob/main/"))
                    self.assertIn(info[key].split("/")[-1], archive.namelist())
                archive.extractall(folder / "plugin")
            skill = folder / "plugin" / prefix
            for mode, filename, field, category, test_id in [
                ("queue", "queue.json", "ids_by_decision", "hold", "row02"),
                ("receipts", "receipts.json", "ids_by_result", "observed", "C01"),
            ]:
                data = (skill / "references" / filename).read_bytes()
                response = subprocess.check_output(
                    [sys.executable, "-B", "-S", "scripts/campaign_cli.py", mode],
                    input=data, cwd=skill, timeout=15)
                report = json.loads(response)
                self.assertIn(test_id, report[field][category])
                self.assertFalse(report["retry_authorized"])
            output = subprocess.check_output([sys.executable, "-I", "-B", "-S", "audit_calendar.py", "--demo"],
                                             cwd=skill.parent / package.CALENDAR, timeout=8)
            self.assertEqual(json.loads(output)["counts"], {"hold": 3, "match": 1, "review": 0})
            self.assertFalse(list(skill.parent.rglob("*.sqlite3")))
