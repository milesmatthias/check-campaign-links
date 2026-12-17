"""Run the same command here or from the standalone skill."""

from pathlib import Path
import sys


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent / "skills" / "check-campaign-links" / "scripts"))
    from campaign_cli import main

    raise SystemExit(main())
