"""Write site/src/data/agent-logos.json from an unpacked Simple Icons npm package.

Usage: python tools/agent_logos.py <path to the unpacked simple-icons package>

Simple Icons (https://simpleicons.org) publishes brand marks as single 24x24 paths under CC0. The marks stay the
trademarks of their owners; the site shows them only to name the agent beside them. An agent with no mark in the
package gets no entry, and the site shows its initial instead: no mark is drawn by hand.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# Agent name as the matrix gives it (before any parenthesis) -> Simple Icons slug. Checked by title and source:
# "amp" in Simple Icons is the AMP web project, not the Amp agent, so Amp is left out on purpose.
SLUGS = {
    "Claude Code": "claude",
    "Gemini CLI": "googlegemini",
    "Qwen Code": "qwen",
    "GitHub Copilot": "githubcopilot",
    "OpenCode": "opencode",
    "Cline": "cline",
    "Cursor": "cursor",
    "Windsurf / Devin": "windsurf",
    "JetBrains Junie": "jetbrains",
    "Zed": "zedindustries",
    "Warp": "warp",
}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print((__doc__ or "").strip().splitlines()[2], file=sys.stderr)
        return 2
    package = Path(argv[1])
    version = json.loads((package / "package.json").read_text(encoding="utf-8"))["version"]
    logos: dict[str, dict[str, str]] = {}
    for agent, slug in SLUGS.items():
        svg = (package / "icons" / f"{slug}.svg").read_text(encoding="utf-8")
        title_m = re.search(r"<title>(.*?)</title>", svg)
        path_m = re.search(r'<path d="([^"]+)"', svg)
        if title_m is None or path_m is None:
            raise SystemExit(f"{slug}: no <title> or <path d> in the icon")
        title, path = title_m.group(1), path_m.group(1)
        if not re.fullmatch(r"[MmLlHhVvCcSsQqTtAaZz0-9.,\- e]+", path):
            raise SystemExit(f"{slug}: unexpected characters in the path data")
        logos[agent] = {"slug": slug, "title": title, "path": path}
    out = Path(__file__).resolve().parent.parent / "site" / "src" / "data" / "agent-logos.json"
    data = {"source": f"simple-icons {version} (CC0 1.0)", "logos": logos}
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"agent-logos: {len(logos)} marks from simple-icons {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
