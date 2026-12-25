"""Write site/src/data/agent-logos.json: each agent's own mark, from published icon sets.

Usage: python tools/agent_logos.py --simple-icons DIR --lobe DIR [--official DIR]

  --simple-icons  an unpacked ``simple-icons`` npm package (https://simpleicons.org, CC0 1.0)
  --lobe          an unpacked ``@lobehub/icons-static-svg`` npm package (https://github.com/lobehub/lobe-icons, MIT)
  --official      a folder holding the files listed in OFFICIAL below, downloaded from the address given for each

Every mark stays the trademark of its owner; the site shows it only to name the agent beside it. The script copies
only path data (checked against a strict pattern), the view box and the fill rule, never attributes, styles or
scripts, so nothing from the icon files reaches the page but shapes. An agent with no mark in any source gets no
entry, and the site shows its initial instead: no mark is drawn by hand.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Agent name as the matrix gives it (before any parenthesis) -> (source, file name without .svg).
# Checked by title and by the agent's own site. An agent's own mark wins over its maker's: Claude Code, Gemini CLI and
# Junie have their own in Lobe Icons. "amp" in Simple Icons is the AMP web project; Lobe Icons' "amp" is the agent.
MARKS: dict[str, tuple[str, str]] = {
    "Claude Code": ("lobe", "claudecode"),
    "Codex CLI": ("lobe", "codex"),
    "Gemini CLI": ("lobe", "geminicli"),
    "Qwen Code": ("simple-icons", "qwen"),
    "Goose": ("lobe", "goose"),
    "GitHub Copilot": ("simple-icons", "githubcopilot"),
    "OpenCode": ("simple-icons", "opencode"),
    "Kilo Code": ("lobe", "kilocode"),
    "Cline": ("simple-icons", "cline"),
    "Cursor": ("simple-icons", "cursor"),
    "Windsurf / Devin": ("simple-icons", "windsurf"),
    "Kiro": ("lobe", "kiro"),
    "JetBrains Junie": ("lobe", "junie"),
    "Amp": ("lobe", "amp"),
    "Zed": ("simple-icons", "zedindustries"),
    "Warp": ("simple-icons", "warp"),
    "Roo Code": ("lobe", "roocode"),
}

# Marks from the agent's own site, or from agents.md, the site of the AGENTS.md format, which shows each supporting
# agent's mark. "paths" picks the mark out of a file that also holds a word; "box" frames it.
OFFICIAL: dict[str, dict[str, object]] = {
    "Continue": {
        "file": "continue-logo-black.svg",
        "url": "https://www.continue.dev/continue-logo-black.svg",
        "paths": [0],  # the hexagon; paths 1-8 spell "Continue"
        "box": "28.3 26.6 50 50",
    },
    "Aider": {
        # The "a" of the VT220 type in Aider's own logo (https://aider.chat/assets/logo.svg), as agents.md draws it.
        "file": "aider.svg",
        "url": "https://agents.md/logos/aider.svg",
        "paths": [0],
        "box": "0 0 24 24",
    },
    "Any agent that reads AGENTS.md": {
        # Published only as a picture: shown as a mask in the ink colour, never redrawn.
        "file": "favicon-light.png",
        "url": "https://agents.md/favicon-light.png",
        "mask": "agents-md.png",
    },
}

PATH_DATA = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9.,\- e]+")
VIEW_BOX = re.compile(r"-?[0-9.]+ -?[0-9.]+ [0-9.]+ [0-9.]+")


def read_mark(svg: str, name: str) -> dict[str, object]:
    """The title, view box, fill rule and path data of a one-colour icon; anything else is refused."""
    other = set(re.findall(r"<([a-zA-Z][\w:-]*)", svg)) - {"svg", "title", "path"}
    if other:
        raise SystemExit(f"{name}: elements other than svg, title and path: {sorted(other)}")
    if re.search(r"\btransform=|\bstroke=|<script|\bon\w+=", svg):
        raise SystemExit(f"{name}: transforms, strokes, scripts or handlers are not copied")
    title = re.search(r"<title>(.*?)</title>", svg)
    box = re.search(r'viewBox="([^"]+)"', svg)
    paths = re.findall(r'<path\b[^>]*?\sd="([^"]+)"', svg)
    if title is None or not paths:
        raise SystemExit(f"{name}: no <title> or no <path d>")
    view_box = box.group(1) if box else "0 0 24 24"
    if not VIEW_BOX.fullmatch(view_box):
        raise SystemExit(f"{name}: unexpected view box {view_box!r}")
    for path in paths:
        if not PATH_DATA.fullmatch(path):
            raise SystemExit(f"{name}: unexpected characters in the path data")
    rule = "evenodd" if re.search(r'fill-rule="evenodd"', svg) else "nonzero"
    return {"title": title.group(1), "viewBox": view_box, "rule": rule, "paths": paths}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--simple-icons", type=Path, required=True)
    parser.add_argument("--lobe", type=Path, required=True)
    parser.add_argument("--official", type=Path)
    args = parser.parse_args(argv)
    sources = {
        "simple-icons": args.simple_icons,
        "lobe": args.lobe,
    }
    versions = {
        key: json.loads((folder / "package.json").read_text(encoding="utf-8"))["version"]
        for key, folder in sources.items()
    }
    credits = {
        "simple-icons": f"Simple Icons {versions['simple-icons']} (CC0 1.0)",
        "lobe": f"Lobe Icons {versions['lobe']} (MIT)",
    }
    logos: dict[str, dict[str, object]] = {}
    for agent, (source, slug) in MARKS.items():
        svg = (sources[source] / "icons" / f"{slug}.svg").read_text(encoding="utf-8")
        logos[agent] = {"source": credits[source], "slug": slug, **read_mark(svg, slug)}
    site = Path(__file__).resolve().parent.parent / "site"
    for agent, spec in OFFICIAL.items():
        if args.official is None:
            raise SystemExit(f"{agent}: its mark is in --official, which was not given")
        file, url = str(spec["file"]), str(spec["url"])
        host = url.split("/")[2]
        if "mask" in spec:
            picture = (args.official / file).read_bytes()
            if not picture.startswith(b"\x89PNG\r\n\x1a\n") or len(picture) > 32_768:
                raise SystemExit(f"{file}: not a small PNG")
            target = site / "public" / "marks" / str(spec["mask"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(picture)
            logos[agent] = {"source": host, "url": url, "mask": f"/marks/{spec['mask']}"}
            continue
        svg = (args.official / file).read_text(encoding="utf-8")
        found = [re.sub(r"\s+", " ", d).strip() for d in re.findall(r'<path\b[^>]*?\sd="([^"]+)"', svg)]
        paths = [found[int(i)] for i in spec["paths"]]  # type: ignore[attr-defined]
        for path in paths:
            if not PATH_DATA.fullmatch(path):
                raise SystemExit(f"{file}: unexpected characters in the path data")
        box = str(spec["box"])
        if not VIEW_BOX.fullmatch(box):
            raise SystemExit(f"{file}: unexpected box {box!r}")
        logos[agent] = {"source": host, "url": url, "title": agent, "viewBox": box, "rule": "nonzero", "paths": paths}
    out = site / "src" / "data" / "agent-logos.json"
    data = {"sources": sorted({str(item["source"]) for item in logos.values()}), "logos": logos}
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"agent-logos: {len(logos)} marks ({', '.join(credits.values())})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
