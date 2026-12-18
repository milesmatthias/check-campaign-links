"""MCPB launcher. Resolve code beside this file in the extracted bundle."""

from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from campaign_cli import main

    raise SystemExit(main(["mcp"]))
