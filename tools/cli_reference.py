"""Generate the CLI reference from the real argparse command tree."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(parser: argparse.ArgumentParser) -> str:
    sections = ["# Command-line reference", "", "Generated from the Pharaohs command parser.", ""]

    def visit(current: argparse.ArgumentParser) -> None:
        sections.extend([f"## `{current.prog}`", "", "```text", current.format_help().rstrip(), "```", ""])
        for action in current._actions:
            if isinstance(action, argparse._SubParsersAction):
                for child in action.choices.values():
                    visit(child)

    visit(parser)
    return "\n".join(sections)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from pharaohs.cli import build_parser

    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check", action="store_true")
    options = args.parse_args()
    p = ROOT / "docs/reference/cli-generated.md"
    # Keep the committed reference independent of the maintainer's terminal width.
    os.environ["COLUMNS"] = "80"
    content = render(build_parser())
    if options.check:
        raise SystemExit(int(p.read_text(encoding="utf-8") != content))
    p.write_text(content, encoding="utf-8", newline="\n")
