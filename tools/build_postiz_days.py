"""Reproduce the date rules embedded in site/calendar/postiz-day.mjs.

Supply IANA's data-only tzdata2026f.tar.gz. Prints the generated block.
Needs Python 3.10+ and the system zic compiler. Does not install zone files.
"""
import hashlib
import json
import re
import struct
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

DIGEST = "01b4a91cec5167ed48c11e8ab78f2048cead78ce94b0cafcad0ae8c5a3044d3d"
INPUTS = "africa antarctica asia australasia europe northamerica southamerica etcetera backward".split()
# Include both sides of the first and last supported local date.
BEGIN = int(datetime(2009, 12, 30, tzinfo=timezone.utc).timestamp())
END = int(datetime(2029, 1, 3, tzinfo=timezone.utc).timestamp())


def changes(file):
    """Initial offset, then pairs of (transition UTC minute, new minutes east)."""
    # Both ends fit in the explicit 32-bit table from zic -b fat.
    data = file.read_bytes()
    if not data.startswith(b"TZif"):
        raise ValueError("Expected TZif")
    count = struct.unpack_from(">I", data, 32)[0]
    points = struct.unpack_from(f">{count}i", data, 44)
    with file.open("rb") as stream:
        zone = ZoneInfo.from_file(stream)

    def east(t):
        seconds = int(datetime.fromtimestamp(t, zone).utcoffset().total_seconds())
        if seconds % 60 or abs(seconds) > 14 * 3600:
            raise ValueError("Unexpected offset")
        return seconds // 60

    offsets = [east(BEGIN)]
    for t in points:
        if BEGIN < t < END and east(t) != offsets[-1]:
            if t % 60 or east(t - 1) != offsets[-1]:
                raise ValueError("Unexpected transition")
            offsets.extend((t // 60, east(t)))
    if east(END - 1) != offsets[-1]:
        raise ValueError("Use untrimmed fat TZif")
    return tuple(offsets)


def generate(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Expected IANA tzdata2026f.tar.gz")
    mapping, groups, rows = {}, {}, []
    with TemporaryDirectory() as home:
        root = Path(home).resolve()
        with tarfile.open(archive, "r:gz") as bundle:
            for name in INPUTS:
                member = bundle.getmember(name)
                if not member.isfile() or member.size > 500_000:
                    raise ValueError("Unexpected time zone input")
                (root / name).write_bytes(bundle.extractfile(member).read())
        subprocess.run(["zic", "-b", "fat", "-d", "zones", *INPUTS], cwd=root, check=True)
        zones = root / "zones"
        for file in sorted(zones.rglob("*")):
            name = file.relative_to(zones).as_posix()
            if not file.is_file() or ("/" not in name and name != "UTC"):
                continue
            if not re.fullmatch(r"[A-Za-z0-9_+/-]+", name) or not file.resolve().is_relative_to(zones):
                raise ValueError("Unexpected time zone name")
            offsets = changes(file)
            if offsets not in groups:
                groups[offsets] = len(rows)
                rows.append(offsets)
            mapping[name] = groups[offsets]
    if len(mapping) != 554:
        raise ValueError("Expected the complete 2026f zone set")
    print("// BEGIN IANA 2026f")
    print("const zones = " + json.dumps(mapping, sort_keys=True, indent=2) + ";")
    print("const offsets = [")
    for row in rows:
        print("  " + json.dumps(row, separators=(",", ":")) + ",")
    print("];")
    print("// END IANA 2026f")


if __name__ == "__main__":
    generate(Path(sys.argv[1]).resolve())
