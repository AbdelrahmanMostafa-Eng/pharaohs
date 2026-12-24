"""Run the Pharaohs MCP server (read-only tools; ledgers are read inside the working directory) from the copy of Pharaohs bundled with this plugin."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from pharaohs.mcp import serve  # noqa: E402

raise SystemExit(serve(Path.cwd(), skills=Path(__file__).resolve().parent.parent / "skills"))
