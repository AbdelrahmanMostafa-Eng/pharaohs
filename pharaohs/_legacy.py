"""The deprecated pre-1.0 command name: same behaviour, plus one notice on stderr.

The installed legacy command points here rather than at the legacy package, so
running it prints exactly one line of notice and no ``DeprecationWarning`` text.
"""

from __future__ import annotations

import sys

from ._identity import LEGACY_NAME, NAME

NOTICE = f"'{LEGACY_NAME}' is deprecated and will be removed after 1.0.x; use '{NAME}' instead."


def main(argv: list[str] | None = None) -> int:
    print(NOTICE, file=sys.stderr)
    from .cli import main as run

    return run(argv)
