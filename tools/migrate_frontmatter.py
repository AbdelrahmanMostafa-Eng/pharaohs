"""Move every SKILL.md to the Agent Skills front matter layout (decision D13).

The spec allows ``name``, ``description``, ``license``, ``compatibility``, ``metadata`` and ``allowed-tools``. This
script sets ``name`` to the directory name and moves the other fields into ``metadata`` as strings. The body below
the front matter is kept byte for byte. A file is written only if reading the new text gives exactly the dictionary
the old text gave, and the run stops before writing anything if any file fails that check.

Dry run (default) reports what would change; ``--write`` rewrites the files.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pharaohs.skilllib.frontmatter import (  # noqa: E402
    is_spec_layout,
    parse_front_matter,
    parse_raw_front_matter,
    render_spec,
    spec_problems,
)


def _body_start(text: str) -> int:
    """Offset just past the closing ``---`` line of the front matter."""
    first = text.index("\n") + 1
    offset = first
    for line in text[first:].splitlines(keepends=True):
        offset += len(line)
        if line.strip() == "---":
            return offset
    raise ValueError("no closing front matter delimiter")


def migrate_text(text: str) -> str:
    internal, _ = parse_front_matter(text)
    prefix = "\ufeff" if text.startswith("\ufeff") else ""
    return prefix + render_spec(internal) + text[_body_start(text) :]


def plan(root: Path) -> tuple[dict[Path, str], list[str]]:
    changes: dict[Path, str] = {}
    problems: list[str] = []
    for path in sorted((root / "skills").rglob("SKILL.md")):
        text = path.read_bytes().decode("utf-8")
        raw, _ = parse_raw_front_matter(text)
        if is_spec_layout(raw):
            continue
        relative = path.relative_to(root).as_posix()
        try:
            new = migrate_text(text)
        except (ValueError, KeyError) as error:
            problems.append(f"{relative}: {error}")
            continue
        new_raw, new_body = parse_raw_front_matter(new)
        before, old_body = parse_front_matter(text)
        after, _ = parse_front_matter(new)
        if list(after.items()) != list(before.items()) or new_body != old_body:
            problems.append(f"{relative}: does not read back identically")
        problems.extend(f"{relative}: {issue}" for issue in spec_problems(new_raw, path.parent.name))
        changes[path] = new
    return changes, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=str(ROOT))
    parser.add_argument("--write", action="store_true", help="rewrite the files (default: dry run)")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    changes, problems = plan(root)
    for problem in problems:
        print(f"problem: {problem}")
    print(f"{len(changes)} skill(s) to migrate; {len(problems)} problem(s)")
    if problems:
        return 1
    if args.write:
        for path, text in changes.items():
            path.write_bytes(text.encode("utf-8"))
        print(f"wrote {len(changes)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
