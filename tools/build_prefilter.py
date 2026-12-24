"""Build ``pharaohs/policy/prefilter.json``: the literals each policy pattern needs before it can match.

The engine skips a pattern for a text that contains none of its literals (see ``pharaohs/policy/_lazy.py``). The
analysis is ``pharaohs.policy._literals.necessary``; ``tests/test_policy_lazy.py`` checks that the table is fresh
and that skipping never changes an answer.

Run: ``PYTHONPATH=. python3 tools/build_prefilter.py [--check]``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "pharaohs" / "policy" / "prefilter.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pharaohs.policy  # noqa: E402,F401  (importing the engine registers every pattern)
from pharaohs.policy import _lazy, _literals  # noqa: E402


def build() -> str:
    patterns: dict[str, list[object]] = {}
    for pattern in _lazy.REGISTRY:
        found = _literals.necessary(pattern._source, pattern._flags)
        if found is None:
            continue
        ignorecase = bool(pattern.compiled.flags & 2)  # re.IGNORECASE, inline flags included
        patterns[_lazy.key(pattern._source, pattern._flags)] = [ignorecase, sorted(found)]
    data = {
        "format": "pharaohs.prefilter/v1",
        "source": "tools/build_prefilter.py",
        "patterns": dict(sorted(patterns.items())),
    }
    return json.dumps(data, indent=1, ensure_ascii=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the table is stale instead of writing it")
    args = parser.parse_args(argv)
    text = build()
    current = TABLE.read_text(encoding="utf-8") if TABLE.exists() else ""
    if args.check:
        if current != text:
            print(f"{TABLE.relative_to(ROOT).as_posix()} is stale; run tools/build_prefilter.py", file=sys.stderr)
            return 1
        print("prefilter table is fresh")
        return 0
    TABLE.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {len(json.loads(text)['patterns'])} entries to {TABLE.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
