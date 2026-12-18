"""Create a portable skills-only plugin. The ZIP contains no hooks or configured MCP servers."""
from pathlib import Path

import package


def build(dest, contents=None):
    if contents is None:
        contents = package.skill_files()
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    return package.archive(dest, package.plugin(contents))


if __name__ == "__main__":
    out = package.ROOT / "dist" / (package.NAME + "-plugin.zip")
    print(build(out) + "  " + out.name)
