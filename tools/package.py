"""Build two deterministic ZIP archives from an explicit list of public files."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
NAME = "check-campaign-links"
SKILL = ROOT / "skills" / NAME
SCRIPTS = ("audit_queue.py", "campaign_cli.py", "check.py", "receipts.py", "local_history.py")
REFERENCES = (
    "guide.md", "activity.md", "rules.json", "queue.json", "receipts.json",
    "plan.json", "saved.json", "forecast.json",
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


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    files = (
        ["SKILL.md", "agents/openai.yaml", "LICENSE.txt"]
        + ["scripts/" + name for name in SCRIPTS]
        + ["references/" + name for name in REFERENCES]
    )
    contents = {}
    for name in files:
        path = SKILL / name
        if path.is_symlink() or not path.resolve().is_relative_to(SKILL.resolve()):
            raise ValueError("A packaged path leaves the skill")
        contents[name] = path.read_bytes()
    if contents["LICENSE.txt"] != (ROOT / "LICENSE").read_bytes():
        raise ValueError("Check the two copies of the license")

    skill = {NAME + "/" + name: body for name, body in contents.items()}
    command = {
        name.removeprefix("scripts/"): body for name, body in contents.items()
        if name.startswith(("scripts/", "references/")) or name == "LICENSE.txt"
    }
    command["__main__.py"] = ENTRY
    hashes = []
    for filename, data in [(NAME + ".pyz", command), (NAME + ".zip", skill)]:
        hashes.append(archive(output / filename, data) + "  " + filename)
    (output / "SHA256SUMS").write_bytes(("\n".join(hashes) + "\n").encode("ascii"))


if __name__ == "__main__":
    build(ROOT / "dist")
