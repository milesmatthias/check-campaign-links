"""Create a portable skills-only plugin. The ZIP contains no hooks or configured MCP servers."""
import json
from pathlib import Path

import package


EXTRA = ("plugin.json", "assets/icon.png", "LICENSE", "PRIVACY.md", "SUPPORT.md")


def build(dest, contents=None):
    if contents is None:
        contents = package.skill_files()
    files = {"skills/" + package.NAME + "/" + key: data for key, data in contents.items()}
    for name in EXTRA:
        path = package.ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(package.ROOT):
            raise ValueError("Unexpected package path")
        files[name] = path.read_bytes()
    manifest = json.loads(files["plugin.json"])
    if manifest["name"] != package.NAME or set(manifest) & {"mcpServers", "hooks", "agents", "commands"}:
        raise ValueError("Expected a portable skills-only plugin")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    return package.archive(dest, files)


if __name__ == "__main__":
    out = package.ROOT / "dist" / (package.NAME + "-plugin.zip")
    print(build(out) + "  " + out.name)
