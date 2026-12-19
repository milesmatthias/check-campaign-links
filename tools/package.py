"""Build the deterministic command, skill and MCP bundle from an explicit list of public files."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
NAME = "check-campaign-links"
SKILL = ROOT / "skills" / NAME
CALENDAR = "audit-postiz-queue"
TIMEOUT = "reconcile-postiz-timeout"
THREAD = "verify-bluesky-thread"
LENGTH = "check-postiz-bluesky-length"
WEBHOOK = "diagnose-postiz-webhook"
SCRIPTS = ("audit_queue.py", "campaign_cli.py", "check.py", "receipts.py", "local_history.py", "offline_mcp.py", "queue_scan.py", "verify_thread.py")
REFERENCES = (
    "guide.md", "activity.md", "rules.json", "queue.json", "receipts.json",
    "plan.json", "saved.json", "forecast.json", "postiz-tool.json",
)
ENTRY = b"from campaign_cli import main\nraise SystemExit(main())\n"


def archive(path, contents):
    # Fixed headers and no compression keep the bytes stable across zlib versions.
    with ZipFile(path, "w") as package:
        for name, body in sorted(contents.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, body)
    return sha256(path.read_bytes()).hexdigest()


def calendar_files():
    """This skill deliberately needs only files at the top of its folder."""
    folder = ROOT / "skills" / CALENDAR
    files = {}
    for name in ("SKILL.md", "audit_calendar.py", "scan_queue.py", "LICENSE.txt"):
        file = folder / name
        if file.is_symlink() or not file.resolve().is_relative_to((ROOT / "skills").resolve()):
            raise ValueError("Unexpected calendar path")
        files[name] = file.read_bytes()
    if files["LICENSE.txt"] != (ROOT / "LICENSE").read_bytes():
        raise ValueError("Check the calendar license")
    return files


def guide_files(skill):
    """These skills also work in directories that omit companion files."""
    if skill not in (TIMEOUT, WEBHOOK):
        raise ValueError("Expected a guide skill")
    folder = ROOT / "skills" / skill
    if folder.is_symlink() or not folder.resolve().is_relative_to(ROOT):
        raise ValueError("Unexpected skill path")
    files = {}
    names = ("SKILL.md", "LICENSE.txt") + (("check_timeout.py",) if skill == TIMEOUT else ())
    for name in names:
        file = folder / name
        if file.is_symlink() or not file.resolve().is_relative_to(folder.resolve()):
            raise ValueError("Unexpected file in guide skill")
        files[name] = file.read_bytes()
    if files["LICENSE.txt"] != (ROOT / "LICENSE").read_bytes():
        raise ValueError("Check the skill license")
    return files


def timeout_files():
    return guide_files(TIMEOUT)


def thread_files():
    """Verify the exact copy shared with the primary skill, MCP bundle and command."""
    files = {}
    folder = ROOT / "skills" / THREAD
    for name in ("SKILL.md", "verify_thread.py", "LICENSE.txt"):
        path = folder / name
        if path.is_symlink() or not path.resolve().is_relative_to((ROOT / "skills").resolve()):
            raise ValueError("Unexpected thread path")
        files[name] = path.read_bytes()
    if files["LICENSE.txt"] != (ROOT / "LICENSE").read_bytes():
        raise ValueError("Check the thread license")
    if files["verify_thread.py"] != (SKILL / "scripts" / "verify_thread.py").read_bytes():
        raise ValueError("Sync the thread checker with the primary skill copy")
    return files


def length_files():
    """Keep the standalone checker identical to the copy published on the website."""
    folder = ROOT / "skills" / LENGTH
    if folder.resolve() != folder or not folder.is_dir():
        raise ValueError("Unexpected length directory")
    files = {}
    for name in ("SKILL.md", "postiz_bluesky.py", "LICENSE.txt"):
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected length file")
        files[name] = path.read_bytes()
    if files["LICENSE.txt"] != (ROOT / "LICENSE").read_bytes():
        raise ValueError("Check the length skill license")
    if files["postiz_bluesky.py"] != (ROOT / "site/length/postiz_bluesky.py").read_bytes():
        raise ValueError("Sync the length checker with the standalone file")
    return files


def plugin(contents):
    """All six reviewed skills, with the same file inventory as the web index."""
    files = {"skills/" + NAME + "/" + key: data for key, data in contents.items()}
    files.update({"skills/" + CALENDAR + "/" + key: data for key, data in calendar_files().items()})
    files.update({"skills/" + TIMEOUT + "/" + key: data for key, data in timeout_files().items()})
    files.update({"skills/" + THREAD + "/" + key: data for key, data in thread_files().items()})
    files.update({"skills/" + LENGTH + "/" + key: data for key, data in length_files().items()})
    files.update({"skills/" + WEBHOOK + "/" + key: data for key, data in guide_files(WEBHOOK).items()})
    for name in ("plugin.json", "assets/icon.png", "LICENSE", "PRIVACY.md", "SUPPORT.md"):
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("Unexpected package path")
        files[name] = path.read_bytes()
    manifest = json.loads(files["plugin.json"])
    if manifest["name"] != NAME or set(manifest) & {"mcpServers", "hooks", "agents", "commands"}:
        raise ValueError("Expected a portable skills-only plugin")
    return files


def bundle(contents):
    """Only the fixed stdio tools. No local history, environment or installation hook."""
    payload = {
        "manifest.json": (ROOT / "mcp" / "manifest.json").read_bytes(),
        "server/main.py": (ROOT / "mcp" / "main.py").read_bytes(),
        "icon.png": (ROOT / "assets" / "icon.png").read_bytes(),
        "LICENSE.txt": contents["LICENSE.md"],
        "references/rules.json": contents["references/rules.json"],
    }
    for file in ("audit_queue.py", "campaign_cli.py", "check.py", "offline_mcp.py", "receipts.py", "queue_scan.py", "verify_thread.py"):
        payload["server/" + file] = contents["scripts/" + file]
    return payload


def catalog(manifest, digest):
    origin = "https://github.com/milesmatthias/" + NAME
    version = manifest["version"]
    info = {
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": "io.github.milesmatthias/" + NAME,
        "title": manifest["display_name"],
        "description": "Find duplicate Postiz posts and changed links. Check Bluesky records before retrying. Runs offline.",
        "version": version,
        "repository": {"url": origin, "source": "github"},
        "packages": [{
            "registryType": "mcpb",
            "identifier": f"{origin}/releases/download/v{version}/{NAME}.mcpb",
            "fileSha256": digest,
            "transport": {"type": "stdio"},
        }],
    }
    return (json.dumps(info, indent=2) + "\n").encode()


def skill_files():
    """Use the same explicit allowlist for releases and website discovery."""
    files = (
        ["SKILL.md", "agents/openai.yaml", "LICENSE.md"]
        + ["scripts/" + name for name in SCRIPTS]
        + ["references/" + name for name in REFERENCES]
    )
    contents = {}
    for name in files:
        path = SKILL / name
        if path.is_symlink() or not path.resolve().is_relative_to(SKILL.resolve()):
            raise ValueError("A packaged path leaves the skill")
        contents[name] = path.read_bytes()
    if contents["LICENSE.md"] != (ROOT / "LICENSE").read_bytes():
        raise ValueError("Check the two copies of the license")

    return contents


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    contents = skill_files()
    skill = {NAME + "/" + name: body for name, body in contents.items()}
    calendar = {CALENDAR + "/" + name: body for name, body in calendar_files().items()}
    command = {
        name.removeprefix("scripts/"): body for name, body in contents.items()
        if name.startswith(("scripts/", "references/")) or name == "LICENSE.md"
    }
    command["__main__.py"] = ENTRY
    hashes = []
    for filename, data in [(NAME + ".pyz", command), (NAME + ".zip", skill),
                           (CALENDAR + ".zip", calendar), (NAME + "-plugin.zip", plugin(contents))]:
        hashes.append(archive(output / filename, data) + "  " + filename)
    mcp = bundle(contents)
    file = NAME + ".mcpb"
    digest = archive(output / file, mcp)
    hashes.append(digest + "  " + file)
    metadata = catalog(json.loads(mcp["manifest.json"]), digest)
    (output / "server.json").write_bytes(metadata)
    hashes.append(sha256(metadata).hexdigest() + "  server.json")
    (output / "SHA256SUMS").write_bytes(("\n".join(hashes) + "\n").encode("ascii"))


if __name__ == "__main__":
    build(ROOT / "dist")
