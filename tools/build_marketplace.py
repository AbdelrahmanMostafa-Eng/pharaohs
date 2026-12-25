"""Write the Claude Code marketplace at the repository root, so Claude Code users can install from GitHub.

Usage: python tools/build_marketplace.py [--check]

Inside Claude Code:

    /plugin marketplace add AbdelrahmanMostafa-Eng/pharaohs
    /plugin install pharaohs@pharaohs

The plugin is the one ``pharaohs plugin --agent claude-code`` builds (the hook, the read-only MCP tools, a slash
command and the canon skills, with its own copy of the package), written to ``plugins/pharaohs``. ``--check``
exits 1 when the committed copy differs from what this would write: run the tool after changing the package.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from pharaohs.adapters import claude_code  # noqa: E402

PLUGIN_DIR = "plugins/pharaohs"


def expected() -> dict[str, bytes]:
    marketplace = {
        "name": "pharaohs",
        "description": "Pharaohs for Claude Code: a risk hook that asks or denies by assessed risk, read-only MCP "
        "tools and the canon skills.",
        "owner": {"name": "Pharaohs", "url": "https://github.com/AbdelrahmanMostafa-Eng/pharaohs"},
        "plugins": [
            {
                "name": claude_code.PLUGIN,
                "source": f"./{PLUGIN_DIR}",
                "description": "Risk-aware guardrails for Claude Code: hook, MCP tools and canon skills.",
                "version": claude_code.plugin_version(),
                "homepage": "https://pharaohs-agents.vercel.app",
                "license": "MIT",
            }
        ],
    }
    out = {".claude-plugin/marketplace.json": (json.dumps(marketplace, indent=2) + "\n").encode("utf-8")}
    for item in claude_code.render_plugin(REPO, portable=True):
        out[f"{PLUGIN_DIR}/{item.path}"] = item.content
    return out


def current() -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    marketplace = REPO / ".claude-plugin" / "marketplace.json"
    if marketplace.is_file():
        found[".claude-plugin/marketplace.json"] = marketplace.read_bytes()
    plugin = REPO / PLUGIN_DIR
    for path in sorted(plugin.rglob("*")) if plugin.is_dir() else []:
        if path.is_file() and "__pycache__" not in path.parts:
            found[path.relative_to(REPO).as_posix()] = path.read_bytes()
    return found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail when the committed marketplace is stale")
    args = parser.parse_args(argv)
    want, have = expected(), current()
    stale = sorted(name for name in set(want) | set(have) if want.get(name) != have.get(name))
    if args.check:
        if stale:
            print(
                f"marketplace is stale ({len(stale)} file(s)); run: python tools/build_marketplace.py", file=sys.stderr
            )
            for name in stale[:20]:
                print(f"  {name}", file=sys.stderr)
            return 1
        print(f"marketplace is fresh ({len(want)} files)")
        return 0
    for name in set(have) - set(want):
        (REPO / PurePosixPath(name)).unlink()
    for name, data in want.items():
        path = REPO / PurePosixPath(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file() or path.read_bytes() != data:
            path.write_bytes(data)
    print(f"marketplace: {len(want)} files ({len(stale)} changed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
