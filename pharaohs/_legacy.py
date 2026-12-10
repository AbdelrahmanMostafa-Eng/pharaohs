"""The deprecated pre-1.0 command name: same behaviour, plus one notice on stderr.

The installed legacy command points here. It is the only thing that keeps the
old name; there is no package, module or folder under it.
"""

from __future__ import annotations

import sys

from ._identity import LEGACY_NAME, NAME

NOTICE = f"'{LEGACY_NAME}' is deprecated and will be removed after 1.0.x; use '{NAME}' instead."


def main(argv: list[str] | None = None) -> int:
    print(NOTICE, file=sys.stderr)
    from .cli import main as run

    return run(argv)
