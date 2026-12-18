"""Build a static product page and self-contained Agent Skills indexes. No deployment."""
import argparse
import json
from pathlib import Path

import package


NAME = package.NAME
ORIGIN = "https://softwarebymiles.com"
SCHEMA = "https://schemas.agentskills.io/discovery/0.2.0/schema.json"
STATIC = ("site/index.html", "site/style.css", "site/examples.js", "site/llms.txt",
          "assets/icon.svg", "assets/icon.png", "server.json")


def put_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)


def put_json(path, obj):
    put_file(path, (json.dumps(obj, indent=2) + "\n").encode())


def public_file(name):
    path = package.ROOT / name
    if path.is_symlink() or not path.resolve().is_relative_to(package.ROOT):
        raise ValueError("A site asset leaves the project")
    return path.read_bytes()


def build(output):
    # Never mix local artifacts, credentials or stale archives into a publishable tree.
    output.mkdir(parents=True, exist_ok=False)
    page = output / NAME
    for name in STATIC:
        put_file(page / Path(name).name, public_file(name))
    put_file(output / "_headers", public_file("site/_headers"))
    skill = package.skill_files()
    front = skill["SKILL.md"].decode("utf-8").split("---", 2)[1].splitlines()
    name, = [s.removeprefix("name: ") for s in front if s.startswith("name: ")]
    desc, = [s.removeprefix("description: ") for s in front if s.startswith("description: ")]
    if name != NAME or not 1 <= len(desc.strip()) <= 1024:
        raise ValueError("Check the skill name and description")

    # Discovery readers expect SKILL.md at the ZIP root. A manual install needs its own folder.
    folder = page / "skills"
    folder.mkdir()
    plain = folder / "skill.zip"
    digest = package.archive(plain, skill)
    archive = folder / (NAME + "-" + digest + ".zip")
    plain.rename(archive)
    entry = {"name": name, "description": desc}
    modern = {"$schema": SCHEMA, "skills": [dict(
        entry, type="archive", url=ORIGIN + "/" + archive.relative_to(output).as_posix(),
        digest="sha256:" + digest)]}
    legacy = {"skills": [dict(entry, files=list(skill))]}
    for base in (output, page):
        well_known = base / ".well-known"
        put_json(well_known / "agent-skills" / "index.json", modern)
        put_json(well_known / "skills" / "index.json", legacy)
        for file, content in skill.items():
            put_file(well_known / "skills" / NAME / file, content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new output directory")
    build(parser.parse_args().output)
